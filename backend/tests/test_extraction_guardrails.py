import unittest
from unittest.mock import Mock, patch

from app.graph.nodes import extract_node


class ExtractionGuardrailTests(unittest.TestCase):
    def test_rejects_precedent_copy_and_non_specific_spans(self) -> None:
        section = "Vendor will make the service available 99.5% of each calendar month."
        db = Mock()
        state = {
            "section_id": "section-1",
            "section_ref": "5. Service Levels",
            "section_text": section,
            "model": "test-model",
        }
        model_clauses = [
            {
                "clause_type": "Service Levels",
                "text_span": section,
                "confidence": 1.0,
            },
            {
                "clause_type": "Warranty",
                "text_span": "Vendor shall maintain a minimum of 99.9% monthly uptime for the Service",
                "confidence": 0.7,
            },
            {
                "clause_type": "Assignment",
                "text_span": "this Agreement",
                "confidence": 0.5,
            },
        ]

        with (
            patch("app.graph.nodes.SessionLocal", return_value=db),
            patch("app.graph.nodes.retrieve_precedents", return_value=[]),
            patch("app.graph.nodes.call_json_llm", return_value={"clauses": model_clauses}),
        ):
            clauses = extract_node(state)["clause_results"][0]["clauses"]

        self.assertEqual(clauses, [model_clauses[0]])


if __name__ == "__main__":
    unittest.main()
