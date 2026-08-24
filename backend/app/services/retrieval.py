"""
RAG retrieval layer. Both agents ground themselves through this module:
  - extract_node -> retrieve_precedents()  (template/precedent library)
  - risk_node    -> retrieve_playbook_rules()  (internal risk playbook)

Using pgvector's cosine-distance operator (`<=>`) directly through
SQLAlchemy keeps vectors and their metadata (clause_type, severity_band,
source) in the same Postgres instance the rest of the app already uses —
no second vector-DB service to run or deploy.
"""
import numpy as np
from typing import List

from sqlalchemy.orm import Session

from app.models import PlaybookRule, Precedent
from app.services.embeddings import embed_one


def calculate_cosine_distance(vec1, vec2):
    if not vec1 or not vec2:
        return 1.0
    v1 = np.array(vec1, dtype=np.float32)
    v2 = np.array(vec2, dtype=np.float32)
    dot = np.dot(v1, v2)
    norm_v1 = np.linalg.norm(v1)
    norm_v2 = np.linalg.norm(v2)
    if norm_v1 == 0 or norm_v2 == 0:
        return 1.0
    similarity = dot / (norm_v1 * norm_v2)
    return float(1.0 - similarity)


def retrieve_playbook_rules(db: Session, query_text: str, top_k: int = 4) -> List[PlaybookRule]:
    query_vec = embed_one(query_text)
    all_rules = db.query(PlaybookRule).all()
    all_rules.sort(key=lambda r: calculate_cosine_distance(r.embedding, query_vec))
    return all_rules[:top_k]


def retrieve_playbook_rules_by_category(db: Session, clause_type: str, top_k: int = 4) -> List[PlaybookRule]:
    """Prefer an exact category match first (this is how the risk agent is
    told to check 'does this violate rule X for THIS clause type' rather
    than a generic semantic match), falling back to semantic search over
    all rules when a category has no dedicated entries."""
    exact = db.query(PlaybookRule).filter(PlaybookRule.clause_type == clause_type).all()
    if exact:
        return exact[:top_k]
    return retrieve_playbook_rules(db, clause_type, top_k=top_k)


def retrieve_precedents(db: Session, query_text: str, top_k: int = 4) -> List[Precedent]:
    query_vec = embed_one(query_text)
    all_precedents = db.query(Precedent).all()
    all_precedents.sort(key=lambda p: calculate_cosine_distance(p.embedding, query_vec))
    return all_precedents[:top_k]
