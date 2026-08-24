import hashlib
import logging
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.graph.build_graph import run_pipeline
from app.models import Clause, Contract, Execution, RiskFlag
from app.schemas import AnalyzeTextRequest, ExecutionOut
from app.services.document_parser import extract_text

router = APIRouter(prefix="/api/v1/contracts", tags=["contracts"])
logger = logging.getLogger("mike_ross.contracts")
settings = get_settings()


def _persist_result(db: Session, contract_id: str, result: dict) -> None:
    """Writes the merged clauses/risks into their own queryable tables so
    the Q&A endpoint (app/services/qa.py) can ground follow-up questions
    without re-running the graph or re-reading the raw contract."""
    db.query(Clause).filter(Clause.contract_id == contract_id).delete()
    db.query(RiskFlag).filter(RiskFlag.contract_id == contract_id).delete()

    for c in result.get("clauses", []):
        db.add(
            Clause(
                contract_id=contract_id,
                clause_type=c["clause_type"],
                present=c["present"],
                text_span=c.get("text_span"),
                confidence=c.get("confidence", 0.0),
            )
        )
    for r in result.get("risks", []):
        db.add(
            RiskFlag(
                contract_id=contract_id,
                clause_type=r.get("clause_type"),
                severity=r.get("severity"),
                playbook_rule_id=r.get("playbook_rule_id") if _is_valid_rule_id(db, r.get("playbook_rule_id")) else None,
                rationale=r.get("rationale", ""),
                source_span=r.get("source_span"),
                section_ref=r.get("section_ref"),
            )
        )
    db.commit()


def _is_valid_rule_id(db: Session, rule_id: Optional[str]) -> bool:
    if not rule_id:
        return False
    from app.models import PlaybookRule

    return db.query(PlaybookRule.id).filter(PlaybookRule.id == rule_id).first() is not None


def _run_and_record(db: Session, contract: Contract, raw_text: str, model: Optional[str]) -> Execution:
    execution = Execution(contract_id=contract.id, status="running", model_used=model)
    db.add(execution)
    contract.status = "processing"
    db.commit()
    db.refresh(execution)

    started = datetime.utcnow()
    try:
        result = run_pipeline(contract_id=contract.id, raw_text=raw_text, model=model)
        _persist_result(db, contract.id, result)

        execution.status = "done"
        execution.completed_at = datetime.utcnow()
        execution.model_used = result.get("model_used", model)
        execution.node_trace = [
            {"name": "ingest_node", "status": "done"},
            {"name": "extract_node", "status": "done", "count": len(result.get("clauses", []))},
            {"name": "risk_node", "status": "done", "count": len(result.get("risks", []))},
            {"name": "summarize_node", "status": "done"},
        ]
        execution.result = {
            "contract_status": result.get("contract_status"),
            "metadata": result.get("metadata"),
            "clauses": result.get("clauses"),
            "absence_flags": result.get("absence_flags"),
            "risks": result.get("risks"),
            "risk_matrix": result.get("risk_matrix"),
            "summary": result.get("summary"),
            "confidence": result.get("confidence"),
            "recommendation": result.get("recommendation"),
        }
        contract.status = "done"
    except Exception as e:  # noqa: BLE001 — never let the pipeline 500 the request, record it instead
        logger.exception("Pipeline failed for contract %s", contract.id)
        execution.status = "error"
        execution.completed_at = datetime.utcnow()
        execution.error = str(e)
        contract.status = "error"

    db.commit()
    db.refresh(execution)
    return execution


@router.post("/analyze", response_model=ExecutionOut)
def analyze_text(req: AnalyzeTextRequest, db: Session = Depends(get_db)):
    text_hash = hashlib.sha256(req.contract_text.encode("utf-8")).hexdigest()
    contract = Contract(text_hash=text_hash)
    db.add(contract)
    db.commit()
    db.refresh(contract)

    execution = _run_and_record(db, contract, req.contract_text, req.model)
    return execution


@router.post("/analyze-file", response_model=ExecutionOut)
async def analyze_file(file: UploadFile = File(...), model: Optional[str] = None, db: Session = Depends(get_db)):
    if not file.filename.lower().endswith((".pdf", ".txt")):
        raise HTTPException(400, f'Unsupported file type "{file.filename}" — use .pdf or .txt')

    raw_bytes = await file.read()
    if len(raw_bytes) > settings.MAX_UPLOAD_MB * 1024 * 1024:
        raise HTTPException(400, f"File exceeds {settings.MAX_UPLOAD_MB}MB limit")

    text = extract_text(file.filename, raw_bytes)
    if not text or not text.strip():
        raise HTTPException(400, "No extractable text found (possibly a scanned PDF with no text layer)")

    text_hash = hashlib.sha256(text.encode("utf-8")).hexdigest()

    # Dedup: an identical contract already analyzed doesn't need a fresh (rate-limited) LLM run.
    existing_contract = db.query(Contract).filter(Contract.text_hash == text_hash, Contract.status == "done").first()
    if existing_contract:
        prior = (
            db.query(Execution)
            .filter(Execution.contract_id == existing_contract.id, Execution.status == "done")
            .order_by(Execution.completed_at.desc())
            .first()
        )
        if prior:
            return prior

    contract = Contract(filename=file.filename, text_hash=text_hash)
    db.add(contract)
    db.commit()
    db.refresh(contract)

    execution = _run_and_record(db, contract, text, model)
    return execution


@router.get("/executions", response_model=list[ExecutionOut])
def list_executions(db: Session = Depends(get_db)):
    return db.query(Execution).order_by(Execution.started_at.desc()).limit(50).all()


@router.get("/executions/{execution_id}", response_model=ExecutionOut)
def get_execution(execution_id: str, db: Session = Depends(get_db)):
    execution = db.query(Execution).filter(Execution.id == execution_id).first()
    if not execution:
        raise HTTPException(404, "Execution not found")
    return execution
