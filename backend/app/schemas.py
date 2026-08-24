from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class AnalyzeTextRequest(BaseModel):
    contract_text: str = Field(..., min_length=50)
    model: Optional[str] = None  # LLM model id override from the frontend selector


class ClauseOut(BaseModel):
    clause_type: str
    present: bool
    text_span: Optional[str] = None
    confidence: float = 0.0


class RiskOut(BaseModel):
    clause_type: str
    severity: str
    rationale: str
    playbook_rule_id: Optional[str] = None
    source_span: Optional[str] = None
    section_ref: Optional[str] = None


class RiskMatrixOut(BaseModel):
    commercial: float
    legal: float
    operational: float
    compliance: float
    overall_score: float


class ExecutiveSummaryOut(BaseModel):
    purpose: str
    parties: str
    commercial_overview: str
    key_dates: str
    financial_commitments: str
    major_obligations: str
    significant_risks: str
    important_clauses: str
    recommended_next_steps: str
    narrative: str


class PipelineResultOut(BaseModel):
    contract_status: str
    metadata: Dict[str, str]
    clauses: List[ClauseOut]
    absence_flags: List[str]
    risks: List[RiskOut]
    risk_matrix: RiskMatrixOut
    summary: ExecutiveSummaryOut
    confidence: Dict[str, float]
    recommendation: str


class ExecutionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True, protected_namespaces=())

    id: str
    contract_id: str
    status: str
    model_used: Optional[str] = None
    started_at: datetime
    completed_at: Optional[datetime] = None
    node_trace: List[Dict[str, Any]] = []
    result: Optional[PipelineResultOut] = None
    error: Optional[str] = None

class AskRequest(BaseModel):
    contract_id: str
    question: str = Field(..., min_length=1)
    thread_id: str = "default"
    model: Optional[str] = None


class AskResponse(BaseModel):
    answer: str
    grounded_on: List[str]  # clause_types / risk ids the answer drew from


class ModelOption(BaseModel):
    id: str
    label: str
    is_default: bool


class ModelListResponse(BaseModel):
    models: List[ModelOption]
    fallback_chain: List[str]
