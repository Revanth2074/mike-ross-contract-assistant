"""
The four node types of the Mike Ross graph:

  ingest_node      SEQ  — parse contract text into sections, persist them
  extract_node     PAR  — one instance per section (via Send), clause spans
  risk_node        PAR  — one instance per section (via Send), playbook-grounded
  summarize_node   SEQ  — fan-in: merge, compute risk matrix + recommendation
                           deterministically, write the narrative report

extract_node and risk_node are dispatched independently of each other (see
build_graph.py) so they run as genuinely parallel branches, and neither
waits on the other's output — matching the problem statement's "extraction
and risk-flagging run in parallel across contract sections" requirement.
"""
import json
import logging
import re
from typing import Any, Dict, List

from app.database import SessionLocal
from app.domain import CLAUSE_CATEGORIES, NOT_FOUND
from app.models import Contract, ContractSection
from app.services import document_parser, recommendation
from app.services.llm_client import call_json_llm
from app.services.retrieval import retrieve_playbook_rules, retrieve_precedents

logger = logging.getLogger("mike_ross.graph")

CATEGORY_LIST = ", ".join(CLAUSE_CATEGORIES)


# ---------------------------------------------------------------- ingest --
def ingest_node(state: Dict[str, Any]) -> Dict[str, Any]:
    db = SessionLocal()
    try:
        parsed = document_parser.split_into_sections(state["raw_text"])
        sections_payload: List[Dict[str, Any]] = []
        for s in parsed:
            row = ContractSection(
                contract_id=state["contract_id"],
                section_index=s.index,
                section_ref=s.ref,
                raw_text=s.text,
            )
            db.add(row)
            db.flush()  # assign row.id without committing yet
            sections_payload.append(
                {
                    "section_id": row.id,
                    "section_index": s.index,
                    "section_ref": s.ref,
                    "section_text": s.text,
                }
            )
        db.commit()
        return {"sections": sections_payload}
    finally:
        db.close()


# --------------------------------------------------------- extract (PAR) --
EXTRACT_SYSTEM_PROMPT = f"""You are the clause-extraction agent inside "Mike Ross", an enterprise \
vendor-contract review assistant modeled on a sharp, playbook-fluent legal associate who reads every \
word that matters. You are given ONE section of a contract plus retrieved precedent examples for \
calibration only.

Identify which of these clause categories have evidence in THIS SECTION ONLY:
{CATEGORY_LIST}

Rules:
- Only report a category if you find real evidence for it in this section's text.
- text_span must be extracted VERBATIM from the section — never paraphrase, never invent.
- confidence is 0.0-1.0, reflecting how clearly the span matches the category.
- Do not use the precedent examples as a source of text — they are reference only.

Respond with ONLY a JSON object, no markdown fences, no commentary:
{{"clauses": [{{"clause_type": "<one of the categories above>", "text_span": "...", "confidence": 0.0}}]}}
If no categories are found in this section, respond {{"clauses": []}}.
"""


def extract_node(state: Dict[str, Any]) -> Dict[str, Any]:
    db = SessionLocal()
    try:
        precedents = retrieve_precedents(db, state["section_text"], top_k=3)
        precedent_block = "\n".join(f"- [{p.clause_type}] {p.text[:300]}" for p in precedents) or "(none retrieved)"

        user_prompt = (
            f"Reference precedent examples (calibration only, do not copy):\n{precedent_block}\n\n"
            f"--- Section to analyze ---\n{state['section_text']}"
        )

        try:
            result = call_json_llm(
                EXTRACT_SYSTEM_PROMPT, user_prompt, model=state.get("model"), temperature=0.1, max_tokens=1500
            )
            clauses = _validate_extracted_clauses(state["section_text"], result.get("clauses", []))
        except Exception as e:  # noqa: BLE001 — a single section failing must not kill the run
            logger.error("extract_node failed for section %s: %s", state["section_ref"], e)
            clauses = []

        return {
            "clause_results": [
                {
                    "section_id": state["section_id"],
                    "section_ref": state["section_ref"],
                    "clauses": clauses,
                }
            ]
        }
    finally:
        db.close()


def _source_verbatim_span(section_text: str, proposed_span: Any) -> str | None:
    if not isinstance(proposed_span, str):
        return None
    proposed = proposed_span.strip()
    if len(proposed) < 20:
        return None

    exact_start = section_text.find(proposed)
    if exact_start >= 0:
        return section_text[exact_start : exact_start + len(proposed)]

    casefold_start = section_text.casefold().find(proposed.casefold())
    if casefold_start >= 0:
        return section_text[casefold_start : casefold_start + len(proposed)]

    # PDF extraction can alter line wrapping. Accept whitespace differences
    # only when the resulting span still maps directly to source characters.
    pieces = [re.escape(piece) for piece in proposed.split()]
    if not pieces:
        return None
    match = re.search(r"\s+".join(pieces), section_text, flags=re.IGNORECASE)
    return match.group(0) if match else None


def _validate_extracted_clauses(section_text: str, clauses: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    validated: List[Dict[str, Any]] = []
    for clause in clauses:
        clause_type = clause.get("clause_type")
        if clause_type not in CLAUSE_CATEGORIES:
            continue
        source_span = _source_verbatim_span(section_text, clause.get("text_span"))
        if source_span is None:
            continue
        try:
            confidence = float(clause.get("confidence", 0.0))
        except (TypeError, ValueError):
            confidence = 0.0
        validated.append(
            {
                "clause_type": clause_type,
                "text_span": source_span,
                "confidence": min(1.0, max(0.0, confidence)),
            }
        )
    return validated


# ------------------------------------------------------------ risk (PAR) --
def _triggered_rule_matches(section_text: str, rules: List[Any]) -> List[tuple[Any, re.Match[str]]]:
    matches: List[tuple[Any, re.Match[str]]] = []
    for rule in rules:
        pattern = getattr(rule, "red_flag_pattern", None)
        if not pattern:
            continue
        try:
            match = re.search(pattern, section_text, flags=re.IGNORECASE | re.DOTALL)
        except re.error as exc:
            logger.warning("Skipping invalid playbook regex for rule %s: %s", getattr(rule, "id", "?"), exc)
            continue
        if match:
            matches.append((rule, match))
    return matches


def _sentence_containing_match(section_text: str, match: re.Match[str]) -> str:
    left_boundaries = [section_text.rfind(mark, 0, match.start()) for mark in (".", "!", "?", "\n")]
    start = max(left_boundaries) + 1
    right_boundaries = [
        index
        for mark in (".", "!", "?", "\n")
        if (index := section_text.find(mark, match.end())) >= 0
    ]
    end = min(right_boundaries) + 1 if right_boundaries else len(section_text)
    return section_text[start:end].strip()


def _evaluate_pattern_risks(section_text: str, rules: List[Any], section_ref: str) -> List[Dict[str, Any]]:
    """Convert only explicit playbook-pattern matches into risk flags.

    The LLM is intentionally not the authority for deterministic trigger
    conditions. Rules without a pattern describe contract-wide absence or
    policy decisions and cannot be proven from one section, so they are left
    to the summarizer's contract-wide absence analysis.
    """
    risks: List[Dict[str, Any]] = []
    for rule, match in _triggered_rule_matches(section_text, rules):
        risks.append(
            {
                "clause_type": rule.clause_type,
                "severity": rule.severity_band,
                "playbook_rule_id": rule.id,
                "rationale": rule.rule_text,
                "source_span": _sentence_containing_match(section_text, match),
                "section_ref": section_ref,
            }
        )
    return risks


def risk_node(state: Dict[str, Any]) -> Dict[str, Any]:
    db = SessionLocal()
    try:
        rules = retrieve_playbook_rules(db, state["section_text"], top_k=5)
        risks = _evaluate_pattern_risks(state["section_text"], rules, state["section_ref"])

        return {
            "risk_results": [
                {
                    "section_id": state["section_id"],
                    "section_ref": state["section_ref"],
                    "risks": risks,
                }
            ]
        }
    finally:
        db.close()


# ------------------------------------------------------- summarize (SEQ) --
METADATA_SYSTEM_PROMPT = """Extract contract metadata from the excerpts below. For any field you cannot \
find evidence for, use the exact string "Not specified in contract" — never omit a key, never guess. \
Respond with ONLY JSON: {"title": "...", "agreement_type": "...", "parties": "...", "effective_date": "...", \
"expiration_date": "...", "contract_value": "...", "governing_law": "...", "notice_period": "..."}
"""

SUMMARY_SYSTEM_PROMPT = """You are the summarizer agent inside "Mike Ross". You will be given ONLY the \
already-extracted clauses, flagged risks, metadata, and risk matrix for a contract — never the raw \
contract text. Compile a severity-ranked executive summary strictly from this structured data. Do not \
introduce any claim, party, date, or figure that isn't present in the data you were given — this report \
will be checked for faithfulness against the source data.

Respond with ONLY JSON, 1-3 plain-language sentences per field (narrative: 4-6 sentences):
{"purpose": "...", "parties": "...", "commercial_overview": "...", "key_dates": "...", \
"financial_commitments": "...", "major_obligations": "...", "significant_risks": "...", \
"important_clauses": "...", "recommended_next_steps": "...", "narrative": "..."}
Do not state a formal recommendation code (e.g. HIGH_RISK_IMMEDIATE_REVIEW) — that is computed separately.
"""


def _merge_clauses(clause_results: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    best: Dict[str, Dict[str, Any]] = {}
    for entry in clause_results:
        for c in entry.get("clauses", []):
            ctype = c.get("clause_type")
            if ctype not in CLAUSE_CATEGORIES:
                continue
            conf = float(c.get("confidence", 0) or 0)
            if ctype not in best or conf > best[ctype].get("confidence", 0):
                best[ctype] = {
                    "clause_type": ctype,
                    "present": True,
                    "text_span": c.get("text_span", ""),
                    "confidence": conf,
                }
    # backfill categories with no evidence anywhere as explicitly absent
    merged = []
    for cat in CLAUSE_CATEGORIES:
        merged.append(best.get(cat, {"clause_type": cat, "present": False, "text_span": None, "confidence": 0.0}))
    return merged


def summarize_node(state: Dict[str, Any]) -> Dict[str, Any]:
    clauses = _merge_clauses(state.get("clause_results", []))
    absence = recommendation.absence_flags(clauses)

    risks: List[Dict[str, Any]] = []
    for entry in state.get("risk_results", []):
        risks.extend(entry.get("risks", []))

    risk_matrix = recommendation.compute_risk_matrix(risks)

    # One lightweight metadata pass over the head of the contract, grounded
    # by the clause spans already found (cheaper and more reliable than
    # re-reading the whole document again).
    clause_context = "\n".join(f"[{c['clause_type']}] {c['text_span']}" for c in clauses if c.get("text_span"))
    metadata_prompt = f"Extracted clause excerpts:\n{clause_context}\n\nBeginning of contract:\n{state['raw_text'][:3000]}"
    try:
        metadata_result = call_json_llm(
            METADATA_SYSTEM_PROMPT, metadata_prompt, model=state.get("model"), temperature=0.0, max_tokens=500
        )
    except Exception as e:  # noqa: BLE001
        logger.error("metadata extraction failed: %s", e)
        metadata_result = {}
    metadata = {
        k: metadata_result.get(k, NOT_FOUND)
        for k in (
            "title",
            "agreement_type",
            "parties",
            "effective_date",
            "expiration_date",
            "contract_value",
            "governing_law",
            "notice_period",
        )
    }

    confidence = recommendation.compute_confidence(metadata, clauses)

    summary_input = json.dumps(
        {"metadata": metadata, "clauses": clauses, "risks": risks, "risk_matrix": risk_matrix, "absence_flags": absence}
    )
    try:
        summary = call_json_llm(
            SUMMARY_SYSTEM_PROMPT, summary_input, model=state.get("model"), temperature=0.0, max_tokens=900
        )
        model_used = summary.pop("_model_used", state.get("model"))
    except Exception as e:  # noqa: BLE001
        logger.error("summary generation failed: %s", e)
        summary = {k: "Not available." for k in (
            "purpose", "parties", "commercial_overview", "key_dates", "financial_commitments",
            "major_obligations", "significant_risks", "important_clauses", "recommended_next_steps", "narrative",
        )}
        model_used = state.get("model")

    recommendation_code = recommendation.determine_recommendation(metadata, absence, risk_matrix, risks)
    high_count = sum(1 for risk in risks if risk.get("severity") == "high")
    status = recommendation.contract_status(risk_matrix["overall_score"], high_count=high_count)

    return {
        "metadata": metadata,
        "clauses": clauses,
        "absence_flags": absence,
        "risks": risks,
        "risk_matrix": risk_matrix,
        "confidence": confidence,
        "summary": summary,
        "recommendation": recommendation_code,
        "contract_status": status,
        "model_used": model_used,
    }
