import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from app.graph.nodes import risk_node


def rule(rule_id: str, clause_type: str, severity: str, pattern: str):
    return SimpleNamespace(
        id=rule_id,
        clause_type=clause_type,
        severity_band=severity,
        rule_text=f"{clause_type} playbook rule",
        red_flag_pattern=pattern,
    )


class RiskGuardrailTests(unittest.TestCase):
    def run_node(self, section_text: str, rules, llm_risks):
        db = Mock()
        state = {
            "section_id": "section-1",
            "section_ref": "Test section",
            "section_text": section_text,
            "model": "test-model",
        }
        with (
            patch("app.graph.nodes.SessionLocal", return_value=db),
            patch("app.graph.nodes.retrieve_playbook_rules", return_value=rules),
            patch("app.graph.nodes.call_json_llm", return_value={"risks": llm_risks}),
        ):
            return risk_node(state)["risk_results"][0]["risks"]

    def test_rejects_rule_flags_when_the_trigger_pattern_does_not_match(self) -> None:
        cases = [
            (
                "Customer will pay undisputed invoices within thirty (30) days after receipt.",
                rule("payment", "Payment Terms", "medium", r"due on receipt|net 10|net 15"),
            ),
            (
                "These obligations continue for three (3) years after termination.",
                rule("confidentiality", "Confidentiality", "medium", r"survive.{0,20}(6 months|1 year)"),
            ),
            (
                "Vendor will make the service available 99.5% of each calendar month.",
                rule("sla", "Service Levels", "low", r"99(\.0|\.1|\.2|\.3)?%\s*uptime"),
            ),
        ]

        for section_text, playbook_rule in cases:
            with self.subTest(rule=playbook_rule.id):
                risks = self.run_node(
                    section_text,
                    [playbook_rule],
                    [
                        {
                            "clause_type": playbook_rule.clause_type,
                            "severity": playbook_rule.severity_band,
                            "playbook_rule_id": playbook_rule.id,
                            "rationale": "Incorrect model flag",
                            "source_span": section_text,
                        }
                    ],
                )
                self.assertEqual(risks, [])

    def test_uses_the_matching_notice_rule_instead_of_a_false_renewal_rule(self) -> None:
        section = "Vendor may terminate this Agreement at any time, for convenience and without notice."
        notice_rule = rule(
            "notice",
            "Termination",
            "medium",
            r"terminate.{0,100}(immediately|without notice|5 days|10 days|15 days)",
        )
        renewal_rule = rule(
            "renewal",
            "Termination",
            "high",
            r"automatically renew|auto-renewal|shall automatically extend",
        )

        risks = self.run_node(
            section,
            [notice_rule, renewal_rule],
            [
                {
                    "clause_type": "Termination",
                    "severity": "high",
                    "playbook_rule_id": "renewal",
                    "rationale": "Incorrect automatic-renewal claim",
                    "source_span": section,
                }
            ],
        )

        self.assertEqual(len(risks), 1)
        self.assertEqual(risks[0]["playbook_rule_id"], "notice")
        self.assertEqual(risks[0]["severity"], "medium")
        self.assertNotIn("renewal", risks[0]["rationale"].lower())

    def test_adds_a_grounded_flag_when_a_matching_rule_is_omitted_by_the_model(self) -> None:
        section = "Vendor's liability under this Agreement is unlimited for all damages."
        liability_rule = rule(
            "liability",
            "Limitation of Liability",
            "high",
            r"liabilit(?:y|ies).{0,100}(?:unlimited|uncapped|no limitation)|unlimited liability|uncapped",
        )

        risks = self.run_node(section, [liability_rule], [])

        self.assertEqual(len(risks), 1)
        self.assertEqual(risks[0]["playbook_rule_id"], "liability")
        self.assertEqual(risks[0]["source_span"], section)


if __name__ == "__main__":
    unittest.main()
