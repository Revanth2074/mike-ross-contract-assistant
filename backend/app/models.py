import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    JSON,
)
from sqlalchemy.orm import relationship

from app.config import get_settings
from app.database import Base

settings = get_settings()


def gen_id() -> str:
    return str(uuid.uuid4())


def utc_now() -> datetime:
    """Return UTC as a naive datetime for the existing database columns."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Contract(Base):
    __tablename__ = "contracts"

    id = Column(String, primary_key=True, default=gen_id)
    filename = Column(String, nullable=True)
    text_hash = Column(String, index=True, nullable=True)
    status = Column(String, default="uploaded")  # uploaded | processing | done | error
    created_at = Column(DateTime, default=utc_now)

    sections = relationship("ContractSection", back_populates="contract", cascade="all, delete-orphan")
    clauses = relationship("Clause", back_populates="contract", cascade="all, delete-orphan")
    risk_flags = relationship("RiskFlag", back_populates="contract", cascade="all, delete-orphan")
    executions = relationship("Execution", back_populates="contract", cascade="all, delete-orphan")
    messages = relationship("ConversationMessage", back_populates="contract", cascade="all, delete-orphan")


class ContractSection(Base):
    __tablename__ = "contract_sections"

    id = Column(String, primary_key=True, default=gen_id)
    contract_id = Column(String, ForeignKey("contracts.id"), index=True)
    section_index = Column(Integer)
    section_ref = Column(String)
    raw_text = Column(Text)

    contract = relationship("Contract", back_populates="sections")


class Clause(Base):
    __tablename__ = "clauses"

    id = Column(String, primary_key=True, default=gen_id)
    contract_id = Column(String, ForeignKey("contracts.id"), index=True)
    section_id = Column(String, ForeignKey("contract_sections.id"), nullable=True)
    clause_type = Column(String, index=True)
    present = Column(Boolean, default=False)
    text_span = Column(Text, nullable=True)
    confidence = Column(Float, default=0.0)

    contract = relationship("Contract", back_populates="clauses")


class RiskFlag(Base):
    __tablename__ = "risk_flags"

    id = Column(String, primary_key=True, default=gen_id)
    contract_id = Column(String, ForeignKey("contracts.id"), index=True)
    clause_type = Column(String, index=True)
    severity = Column(String)  # low | medium | high
    playbook_rule_id = Column(String, ForeignKey("playbook_rules.id"), nullable=True)
    rationale = Column(Text)
    source_span = Column(Text, nullable=True)
    section_ref = Column(String, nullable=True)

    contract = relationship("Contract", back_populates="risk_flags")
    playbook_rule = relationship("PlaybookRule")


class PlaybookRule(Base):
    """The firm's internal risk playbook — retrievable by clause type via
    vector similarity, not hardcoded into a prompt. This is what makes the
    risk agent check 'does this violate rule X' instead of freelancing."""

    __tablename__ = "playbook_rules"

    id = Column(String, primary_key=True, default=gen_id)
    clause_type = Column(String, index=True)
    rule_text = Column(Text)
    severity_band = Column(String)  # low | medium | high
    red_flag_pattern = Column(Text, nullable=True)
    embedding = Column(JSON)


class Precedent(Base):
    """Template/precedent library used to ground clause extraction."""

    __tablename__ = "precedents"

    id = Column(String, primary_key=True, default=gen_id)
    clause_type = Column(String, index=True)
    source = Column(String, nullable=True)
    text = Column(Text)
    embedding = Column(JSON)


class Execution(Base):
    """One full pipeline run for a contract — mirrors the ExecutionRecord
    pattern (status/nodes/result/error) so the frontend can poll a single
    row for the whole graph's outcome."""

    __tablename__ = "executions"

    id = Column(String, primary_key=True, default=gen_id)
    contract_id = Column(String, ForeignKey("contracts.id"), index=True)
    status = Column(String, default="running")  # running | done | error
    model_used = Column(String, nullable=True)
    started_at = Column(DateTime, default=utc_now)
    completed_at = Column(DateTime, nullable=True)
    node_trace = Column(JSON, default=list)  # [{name, status, duration_ms}]
    result = Column(JSON, nullable=True)
    error = Column(Text, nullable=True)

    contract = relationship("Contract", back_populates="executions")


class ConversationMessage(Base):
    """Backs the post-report follow-up Q&A. Scoped by (contract_id, thread_id)
    so multiple review sessions on the same contract don't bleed together."""

    __tablename__ = "conversation_messages"

    id = Column(String, primary_key=True, default=gen_id)
    contract_id = Column(String, ForeignKey("contracts.id"), index=True)
    thread_id = Column(String, index=True, default="default")
    role = Column(String)  # user | assistant
    content = Column(Text)
    created_at = Column(DateTime, default=utc_now)

    contract = relationship("Contract", back_populates="messages")
