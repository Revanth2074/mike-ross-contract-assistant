import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from app.services.retrieval import retrieve_playbook_rules


class PlaybookRetrievalTests(unittest.TestCase):
    def test_literal_trigger_match_is_not_dropped_by_semantic_top_k(self) -> None:
        semantic_match = SimpleNamespace(
            id="semantic",
            embedding=[1.0, 0.0],
            red_flag_pattern=r"automatically renew",
        )
        literal_match = SimpleNamespace(
            id="literal",
            embedding=[0.0, 1.0],
            red_flag_pattern=r"terminate.{0,100}without notice",
        )
        query = Mock()
        query.all.return_value = [semantic_match, literal_match]
        db = Mock()
        db.query.return_value = query

        with patch("app.services.retrieval.embed_one", return_value=[1.0, 0.0]):
            rules = retrieve_playbook_rules(
                db,
                "Vendor may terminate this Agreement for convenience and without notice.",
                top_k=1,
            )

        self.assertIn(literal_match, rules)


if __name__ == "__main__":
    unittest.main()
