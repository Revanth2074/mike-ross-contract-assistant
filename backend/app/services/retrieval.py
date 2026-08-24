"""
RAG retrieval layer. Both agents ground themselves through this module:
  - extract_node -> retrieve_precedents()  (template/precedent library)
  - risk_node    -> retrieve_playbook_rules()  (internal risk playbook)

Embeddings and their metadata stay in the same relational database as the
rest of the app. The starter corpus is deliberately small, so cosine-distance
ranking in application code remains portable and avoids a separate vector service.
"""
import re
from typing import List

import numpy as np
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

    # A semantic top-k shortlist can miss a rule whose literal trigger is
    # present in the section. Exact playbook matches are mandatory candidates;
    # semantic ranking fills the remaining slots for contextual calibration.
    triggered: List[PlaybookRule] = []
    for rule in all_rules:
        pattern = rule.red_flag_pattern
        if not pattern:
            continue
        try:
            if re.search(pattern, query_text, flags=re.IGNORECASE | re.DOTALL):
                triggered.append(rule)
        except re.error:
            continue

    triggered_ids = {rule.id for rule in triggered}
    semantic_fill = [rule for rule in all_rules if rule.id not in triggered_ids]
    remaining = max(0, top_k - len(triggered))
    return triggered + semantic_fill[:remaining]


def retrieve_precedents(db: Session, query_text: str, top_k: int = 4) -> List[Precedent]:
    query_vec = embed_one(query_text)
    all_precedents = db.query(Precedent).all()
    all_precedents.sort(key=lambda p: calculate_cosine_distance(p.embedding, query_vec))
    return all_precedents[:top_k]
