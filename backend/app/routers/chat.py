from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Contract
from app.schemas import AskRequest, AskResponse
from app.services.qa import answer_question

router = APIRouter(prefix="/api/v1/chat", tags=["chat"])


@router.post("/ask", response_model=AskResponse)
def ask(req: AskRequest, db: Session = Depends(get_db)):
    contract = db.query(Contract).filter(Contract.id == req.contract_id).first()
    if not contract:
        raise HTTPException(404, "Contract not found")

    result = answer_question(db, req.contract_id, req.thread_id, req.question, req.model)
    return result
