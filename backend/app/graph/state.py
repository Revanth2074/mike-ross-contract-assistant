import operator
from typing import Annotated, Any, Dict, List, Optional, TypedDict


class SectionState(TypedDict):
    """Payload dispatched per-section via Send() to both extract_node and
    risk_node — this is what makes them run as true parallel branches
    instead of a for-loop over sections."""

    contract_id: str
    section_id: str
    section_index: int
    section_ref: str
    section_text: str
    model: Optional[str]


class GraphState(TypedDict):
    contract_id: str
    model: Optional[str]
    raw_text: str
    sections: List[Dict[str, Any]]

    # Annotated with operator.add so every Send-dispatched extract_node /
    # risk_node instance appends its result instead of overwriting the
    # previous one — this is the LangGraph map-reduce fan-in pattern.
    clause_results: Annotated[List[Dict[str, Any]], operator.add]
    risk_results: Annotated[List[Dict[str, Any]], operator.add]

    # Populated by summarize_node after both parallel branches join.
    metadata: Dict[str, str]
    clauses: List[Dict[str, Any]]
    absence_flags: List[str]
    risks: List[Dict[str, Any]]
    risk_matrix: Dict[str, float]
    confidence: Dict[str, float]
    summary: Dict[str, str]
    recommendation: str
    contract_status: str
    model_used: Optional[str]
    error: Optional[str]
