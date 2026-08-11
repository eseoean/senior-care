import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from senior_care.escalation import process_overdue_escalations, start_escalation
from senior_care.models import RiskAssessment, RiskStatus
from senior_care.repository import SQLiteRepository


KST = timezone(timedelta(hours=9))
NOW = datetime(2026, 8, 10, 12, 0, tzinfo=KST)


class EscalationTest(unittest.TestCase):
    def test_overdue_attempt_moves_to_next_contact(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            repository = SQLiteRepository(Path(directory) / "test.db")
            repository.initialize()
            repository.set_away_until("resident-001", NOW - timedelta(hours=1))
            incident = repository.create_or_get_open_incident(
                "resident-001",
                RiskAssessment(
                    RiskStatus.CHECKING_RESIDENT,
                    "장시간 무신호",
                    "본인 확인",
                    None,
                    260,
                ),
                NOW,
            )

            first = start_escalation(repository, incident["incident_id"], NOW)
            result = process_overdue_escalations(
                repository, NOW + timedelta(minutes=16)
            )
            attempts = repository.list_escalation_attempts(incident["incident_id"])

        self.assertEqual(first["recipient_type"], "GUARDIAN")
        self.assertEqual(result["created_count"], 1)
        self.assertEqual(result["created_attempts"][0]["recipient_type"], "SOCIAL_WORKER")
        self.assertEqual([attempt["status"] for attempt in attempts], ["EXPIRED", "SENT"])


if __name__ == "__main__":
    unittest.main()
