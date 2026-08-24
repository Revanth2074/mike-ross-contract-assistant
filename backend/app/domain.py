"""
Domain constants shared by the extraction agent, risk agent, recommendation
engine, and seed data. Keeping these in one place means the LLM prompts,
the DB schema, and the deterministic recommendation logic can never drift
out of sync with each other.
"""

# Fixed order matters: every extraction result must report on all 15,
# backfilling `present: false` for anything not found — never omit a key.
CLAUSE_CATEGORIES = [
    "Confidentiality",
    "Intellectual Property",
    "Limitation of Liability",
    "Indemnification",
    "Termination",
    "Force Majeure",
    "Data Protection",
    "Payment Terms",
    "Warranty",
    "Service Levels",
    "Change Management",
    "Governing Law",
    "Dispute Resolution",
    "Assignment",
    "Insurance Requirements",
]

# Maps each clause category to the risk-matrix dimension it contributes to.
# Used by services/recommendation.py to compute risk_matrix deterministically
# from the flagged risks, rather than asking the LLM to self-score a matrix.
CATEGORY_TO_DIMENSION = {
    "Limitation of Liability": "legal",
    "Indemnification": "legal",
    "Governing Law": "legal",
    "Dispute Resolution": "legal",
    "Payment Terms": "commercial",
    "Warranty": "commercial",
    "Service Levels": "commercial",
    "Change Management": "commercial",
    "Termination": "operational",
    "Force Majeure": "operational",
    "Assignment": "operational",
    "Insurance Requirements": "operational",
    "Confidentiality": "compliance",
    "Intellectual Property": "compliance",
    "Data Protection": "compliance",
}

RISK_SEVERITIES = ["low", "medium", "high"]

RECOMMENDATIONS = [
    "READY_FOR_REVIEW",
    "MINOR_REVISIONS_RECOMMENDED",
    "LEGAL_REVIEW_REQUIRED",
    "PROCUREMENT_REVIEW_REQUIRED",
    "HIGH_RISK_IMMEDIATE_REVIEW",
    "REQUEST_MISSING_INFORMATION",
]

NOT_FOUND = "Not specified in contract"

EXECUTION_STATUSES = ["running", "done", "error"]
