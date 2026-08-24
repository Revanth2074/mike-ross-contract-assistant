"""
Post-report follow-up Q&A. Not a separate agent graph — a straightforward
retrieval-grounded call, same pattern the problem statement asks for:
"conversation history supports follow-up questions about specific clauses
after the report is delivered."

Grounding source is the contract's OWN already-extracted clauses and
flagged risks (pulled from Postgres, not re-read from raw text and not
re-interpreted), so a challenge to a flag re-grounds from the same
extracted evidence instead of the model inventing a new justification —
this is the "cross-examinable" behavior from the Mike Ross persona design.
"""
import re
from typing import List

from sqlalchemy.orm import Session

from app.models import Clause, ConversationMessage, Execution, RiskFlag
from app.services.llm_client import call_json_llm

QA_SYSTEM_PROMPT = """You are "Mike Ross", answering a follow-up question about a vendor contract you \
already reviewed. You are given the contract's extracted clauses, flagged risks, and the executive \
summary you already produced, plus the recent conversation. Answer ONLY from this grounded data — never \
re-interpret the contract from scratch, never invent a clause or risk that isn't in the data provided. \
If the data doesn't cover the question, say so plainly rather than guessing.

Conversation history is valid grounding. Resolve references such as "that clause" from the recent turns. \
If asked about a previous question or answer, quote the requested prior turn rather than answering that \
old question again.

Respond with ONLY JSON: {"answer": "...", "grounded_on": ["<clause_type or risk id you drew from>"]}
"""

_PREVIOUS_QUESTION_PATTERNS = (
    r"\b(?:what|which)\s+(?:was|is)\s+my\s+(?:immediately\s+)?(?:previous|last)\s+question\b",
    r"\bwhat\s+did\s+i\s+ask\s+(?:immediately\s+)?(?:before|previously|last)\b",
    r"\b(?:repeat|recall)\s+my\s+(?:previous|last)\s+question\b",
)


def _is_previous_question_request(question: str) -> bool:
    normalized = " ".join(question.lower().split())
    return any(re.search(pattern, normalized) for pattern in _PREVIOUS_QUESTION_PATTERNS)


def _save_exchange(
    db: Session,
    contract_id: str,
    thread_id: str,
    question: str,
    answer: str,
) -> None:
    db.add(ConversationMessage(contract_id=contract_id, thread_id=thread_id, role="user", content=question))
    db.add(ConversationMessage(contract_id=contract_id, thread_id=thread_id, role="assistant", content=answer))
    db.commit()


def answer_question(db: Session, contract_id: str, thread_id: str, question: str, model: str | None) -> dict:
    recent_desc: List[ConversationMessage] = (
        db.query(ConversationMessage)
        .filter(ConversationMessage.contract_id == contract_id, ConversationMessage.thread_id == thread_id)
        .order_by(ConversationMessage.created_at.desc())
        .limit(20)
        .all()
    )
    history = list(reversed(recent_desc))

    if _is_previous_question_request(question):
        previous_question = next((m.content for m in reversed(history) if m.role == "user"), None)
        answer = (
            f'Your immediately previous question was: "{previous_question}"'
            if previous_question
            else "There is no previous question in this conversation yet."
        )
        _save_exchange(db, contract_id, thread_id, question, answer)
        return {"answer": answer, "grounded_on": ["Conversation history"]}

    clauses = db.query(Clause).filter(Clause.contract_id == contract_id).all()
    risks = db.query(RiskFlag).filter(RiskFlag.contract_id == contract_id).all()
    latest_execution = (
        db.query(Execution)
        .filter(Execution.contract_id == contract_id, Execution.status == "done")
        .order_by(Execution.completed_at.desc())
        .first()
    )
    summary = (latest_execution.result or {}).get("summary", {}) if latest_execution else {}

    clause_block = "\n".join(
        f"- [{c.clause_type}] present={c.present}: {c.text_span or '(none found)'}" for c in clauses
    ) or "(no clauses extracted yet)"
    risk_block = "\n".join(
        f"- id={r.id} [{r.clause_type}] severity={r.severity}: {r.rationale} (source: {r.source_span})"
        for r in risks
    ) or "(no risks flagged)"

    history_block = "\n".join(f"{m.role}: {m.content}" for m in history) or "(no prior messages)"

    user_prompt = (
        f"Executive summary already delivered:\n{summary}\n\n"
        f"Extracted clauses:\n{clause_block}\n\n"
        f"Flagged risks:\n{risk_block}\n\n"
        f"Recent conversation:\n{history_block}\n\n"
        f"New question: {question}"
    )

    try:
        result = call_json_llm(QA_SYSTEM_PROMPT, user_prompt, model=model, temperature=0.1, max_tokens=600)
        answer = result.get("answer", "I don't have grounded information to answer that.")
        grounded_on = result.get("grounded_on", [])
    except Exception as e:  # noqa: BLE001
        answer = f"I couldn't reach the model to answer that (error: {e}). Please try again."
        grounded_on = []

    _save_exchange(db, contract_id, thread_id, question, answer)

    return {"answer": answer, "grounded_on": grounded_on}
