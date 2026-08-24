import unittest
from inspect import signature

from app.services.recommendation import contract_status


class ContractStatusTests(unittest.TestCase):
    def test_two_high_risks_force_high_status_even_when_average_is_moderate(self) -> None:
        self.assertIn("high_count", signature(contract_status).parameters)
        self.assertEqual(contract_status(6.0, high_count=2), "high_risk")


if __name__ == "__main__":
    unittest.main()
