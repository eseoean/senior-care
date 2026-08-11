import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from senior_care.analytics import build_operational_summary
from senior_care.escalation import process_overdue_escalations, start_escalation
from senior_care.models import DeviceHealth, Event, EventType, RiskAssessment, RiskStatus
from senior_care.repository import SQLiteRepository


KST = timezone(timedelta(hours=9))
NOW = datetime(2026, 8, 10, 12, 0, tzinfo=KST)


class AnalyticsTest(unittest.TestCase):
    def test_summary_calculates_scoped_operational_kpis(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            repository = SQLiteRepository(Path(directory) / "test.db")
            repository.initialize()
            for index, event_type in enumerate(
                (EventType.MOTION_DETECTED, EventType.REFRIGERATOR_DOOR_OPEN)
            ):
                repository.save_event(
                    Event(
                        event_id=f"evt-kpi-{index}",
                        resident_id="resident-001",
                        device_id=f"device-kpi-{index}",
                        event_type=event_type,
                        occurred_at=NOW - timedelta(minutes=index * 10),
                        device_health=DeviceHealth.NORMAL,
                    ),
                    NOW,
                )
            assessment = RiskAssessment(
                RiskStatus.CHECKING_RESIDENT,
                "장시간 무신호",
                "본인 확인",
                None,
                260,
            )
            safe_incident = repository.create_or_get_open_incident(
                "resident-001", assessment, NOW
            )
            repository.add_incident_response(
                safe_incident["incident_id"],
                "RESIDENT",
                "SAFE",
                "AI 스피커 안전 응답",
                NOW + timedelta(minutes=2),
            )
            escalated_incident = repository.create_or_get_open_incident(
                "resident-001", assessment, NOW + timedelta(minutes=5)
            )
            start_escalation(
                repository, escalated_incident["incident_id"], NOW + timedelta(minutes=5)
            )
            process_overdue_escalations(repository, NOW + timedelta(minutes=21))
            repository.acknowledge_escalation_attempt(
                escalated_incident["incident_id"],
                "SOCIAL_WORKER",
                NOW + timedelta(minutes=25),
            )
            repository.update_consent(
                "resident-001", "PAUSED", "여행 기간 일시 중지", "worker", NOW
            )

            summary = build_operational_summary(
                repository, ["resident-001"], 7, NOW, "성북구 2권역"
            )

        self.assertEqual(summary["events_received"], 2)
        self.assertEqual(summary["incidents_created"], 2)
        self.assertEqual(summary["safety_resolution_rate"], 50.0)
        self.assertEqual(summary["auto_check_success_rate"], 50.0)
        self.assertEqual(summary["escalation_handoff_rate"], 100.0)
        self.assertEqual(summary["average_ack_minutes"], 4.0)
        self.assertEqual(summary["unresolved_incidents"], 1)
        self.assertEqual(summary["consent_collection_stopped"], 1)
        self.assertEqual(len(summary["trend"]), 7)
        self.assertEqual(summary["trend"][-1]["events_received"], 2)


if __name__ == "__main__":
    unittest.main()
