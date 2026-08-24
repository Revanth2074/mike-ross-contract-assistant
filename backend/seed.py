"""
Run once after the database is up:

    python seed.py

Populates the pgvector-backed playbook_rules and precedents tables. Safe
to re-run — it clears and re-inserts both tables each time so the seed
content always matches app/seed_data.py.
"""
from app.database import SessionLocal, init_db
from app.models import PlaybookRule, Precedent
from app.seed_data import PLAYBOOK_RULES, PRECEDENTS
from app.services.embeddings import embed


def main():
    print("Ensuring pgvector extension + tables exist...")
    init_db()

    db = SessionLocal()
    try:
        print("Clearing existing playbook_rules and precedents...")
        db.query(PlaybookRule).delete()
        db.query(Precedent).delete()
        db.commit()

        print(f"Embedding and inserting {len(PLAYBOOK_RULES)} playbook rules...")
        rule_vectors = embed([r["rule_text"] for r in PLAYBOOK_RULES])
        for rule, vec in zip(PLAYBOOK_RULES, rule_vectors):
            db.add(PlaybookRule(**rule, embedding=vec))

        print(f"Embedding and inserting {len(PRECEDENTS)} precedents...")
        precedent_vectors = embed([p["text"] for p in PRECEDENTS])
        for prec, vec in zip(PRECEDENTS, precedent_vectors):
            db.add(Precedent(**prec, embedding=vec))

        db.commit()
        print("Seed complete.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
