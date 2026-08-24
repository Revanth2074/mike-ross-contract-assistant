import unittest
from datetime import datetime, timedelta
from unittest.mock import patch

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base
from app.models import Contract, ConversationMessage
from app.services.qa import answer_question


class ConversationHistoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(self.engine)
        self.db = sessionmaker(bind=self.engine)()
        self.contract_id = "contract-history-test"
        self.thread_id = "thread-history-test"
        self.db.add(Contract(id=self.contract_id, filename="history.pdf"))

        started_at = datetime(2026, 8, 24, 12, 0, 0)
        for index in range(12):
            self.db.add(
                ConversationMessage(
                    contract_id=self.contract_id,
                    thread_id=self.thread_id,
                    role="user",
                    content=f"Question {index}?",
                    created_at=started_at + timedelta(seconds=index * 2),
                )
            )
            self.db.add(
                ConversationMessage(
                    contract_id=self.contract_id,
                    thread_id=self.thread_id,
                    role="assistant",
                    content=f"Answer {index}.",
                    created_at=started_at + timedelta(seconds=index * 2 + 1),
                )
            )
        self.db.commit()

    def tearDown(self) -> None:
        self.db.close()
        self.engine.dispose()

    def test_previous_question_uses_latest_conversation_turn_without_calling_llm(self) -> None:
        with patch(
            "app.services.qa.call_json_llm",
            side_effect=AssertionError("history recall must be deterministic"),
        ) as llm:
            result = answer_question(
                self.db,
                self.contract_id,
                self.thread_id,
                "What was my immediately previous question?",
                model=None,
            )

        self.assertEqual(result["answer"], 'Your immediately previous question was: "Question 11?"')
        self.assertEqual(result["grounded_on"], ["Conversation history"])
        llm.assert_not_called()


if __name__ == "__main__":
    unittest.main()
