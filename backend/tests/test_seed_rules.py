import re
import unittest

from app.seed_data import PLAYBOOK_RULES


class SeedRuleTests(unittest.TestCase):
    def find_pattern(self, clause_type: str, severity: str) -> str:
        return next(
            rule["red_flag_pattern"]
            for rule in PLAYBOOK_RULES
            if rule["clause_type"] == clause_type and rule["severity_band"] == severity
        )

    def test_liability_pattern_matches_liability_followed_by_unlimited(self) -> None:
        text = "Vendor's liability under this Agreement is unlimited for all damages."
        self.assertRegex(text.lower(), re.compile(self.find_pattern("Limitation of Liability", "high")))

    def test_termination_notice_pattern_reaches_without_notice_language(self) -> None:
        text = "Vendor may terminate this Agreement at any time, for convenience and without notice."
        self.assertRegex(text.lower(), re.compile(self.find_pattern("Termination", "medium")))


if __name__ == "__main__":
    unittest.main()
