import unittest
from app.models import Contract, ConversationMessage, Execution


class ModelTimestampTests(unittest.TestCase):
    def test_model_defaults_do_not_use_deprecated_utcnow(self) -> None:
        defaults = (
            Contract.__table__.c.created_at.default.arg,
            Execution.__table__.c.started_at.default.arg,
            ConversationMessage.__table__.c.created_at.default.arg,
        )
        self.assertTrue(all(getattr(default, "__name__", "") != "utcnow" for default in defaults))


if __name__ == "__main__":
    unittest.main()
