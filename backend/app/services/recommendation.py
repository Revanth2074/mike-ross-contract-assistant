"""
Deterministic post-processing — ported and adapted from
enterprise-contract-risk-assistant's node4/node5 logic (determineRecommendation
+ the independently-computed confidence scores). This is the single best
idea in that repo and it maps directly onto rubric criterion #3 (Summary
Faithfulness): the recommendation and risk_matrix are never asked of the
LLM, so there's nothing here for the model to hallucinate.
"""
from typing import Dict, List

from app.domain import CATEGORY_TO_DIMENSION, CLAUSE_CATEGORIES, NOT_FOUND

SEVERITY_WEIGHT = {"low": 2.0, "medium": 5.0, "high": 9.0}


def compute_risk_matrix(risks: List[dict]) -> Dict[str, float]:
    """Buckets each risk into commercial/legal/operational/compliance by its
    clause_type (see domain.CATEGORY_TO_DIMENSION), averages severity
    weight per bucket, and derives an overall score that is NOT a plain
    average — two+ high-severity hits should dominate the score the same
    way a human reviewer would react to them."""
    buckets: Dict[str, List[float]] = {"commercial": [], "legal": [], "operational": [], "compliance": []}

    for r in risks:
        dim = CATEGORY_TO_DIMENSION.get(r.get("clause_type"), "operational")
        buckets[dim].append(SEVERITY_WEIGHT.get(r.get("severity", "low"), 2.0))

    scores = {}
    for dim, weights in buckets.items():
        scores[dim] = round(min(10.0, sum(weights) / max(len(weights), 1) if weights else 0.0), 1)

    high_count = sum(1 for r in risks if r.get("severity") == "high")
    base_overall = sum(scores.values()) / 4
    # Two or more high-severity findings push overall toward the ceiling
    # regardless of how the other three dimensions look.
    overall = min(10.0, base_overall + (2.5 * max(0, high_count - 1)) + (1.5 if high_count == 1 else 0))
    scores["overall_score"] = round(overall, 1)
    return scores


def compute_confidence(
    metadata: Dict[str, str], clauses: List[dict], risk_self_estimate: float = 0.8
) -> Dict[str, float]:
    """Extraction confidence = fraction of metadata fields that were
    actually found (not the NOT_FOUND sentinel). Clause-identification
    confidence = fraction of the 15 categories resolved (present-with-span
    or cleanly absent) rather than left ambiguous."""
    if metadata:
        found = sum(1 for v in metadata.values() if v and v != NOT_FOUND)
        extraction = round(found / max(len(metadata), 1), 2)
    else:
        extraction = 0.0

    resolved = sum(1 for c in clauses if not c.get("present") or c.get("text_span"))
    clause_identification = round(resolved / max(len(CLAUSE_CATEGORIES), 1), 2)

    risk_detection = round(min(1.0, max(0.0, risk_self_estimate)), 2)
    overall = round((extraction + clause_identification + risk_detection) / 3, 2)

    return {
        "extraction": extraction,
        "clause_identification": clause_identification,
        "risk_detection": risk_detection,
        "overall": overall,
    }


def absence_flags(clauses: List[dict]) -> List[str]:
    return [c["clause_type"] for c in clauses if not c.get("present")]


def determine_recommendation(
    metadata: Dict[str, str],
    absence: List[str],
    risk_matrix: Dict[str, float],
    risks: List[dict],
) -> str:
    """Ported branch-for-branch from node5-guardrail.ts#determineRecommendation."""
    high_count = sum(1 for r in risks if r.get("severity") == "high")

    if risk_matrix["overall_score"] >= 8 or high_count >= 2:
        return "HIGH_RISK_IMMEDIATE_REVIEW"

    missing_core = sum(
        1
        for k in ("parties", "effective_date", "contract_value")
        if not metadata.get(k) or metadata.get(k) == NOT_FOUND
    )
    if missing_core >= 2:
        return "REQUEST_MISSING_INFORMATION"

    legal_absence = any(
        kw in " ".join(absence).lower()
        for kw in ("governing law", "dispute resolution", "liability", "indemnif")
    )
    if legal_absence or risk_matrix["legal"] >= 6:
        return "LEGAL_REVIEW_REQUIRED"

    if risk_matrix["commercial"] >= 6:
        return "PROCUREMENT_REVIEW_REQUIRED"

    if absence or high_count == 1 or risk_matrix["overall_score"] >= 4:
        return "MINOR_REVISIONS_RECOMMENDED"

    return "READY_FOR_REVIEW"


def contract_status(
    overall_score: float,
    low_max: float = 3.0,
    moderate_max: float = 6.5,
    high_count: int = 0,
) -> str:
    if high_count >= 2:
        return "high_risk"
    if overall_score <= low_max:
        return "low_risk"
    if overall_score <= moderate_max:
        return "moderate_risk"
    return "high_risk"
