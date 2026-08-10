import unittest
from datetime import datetime, timedelta, timezone

from senior_care.models import Event, EventType, RiskStatus
from senior_care.risk import assess_risk


KST = timezone(timedelta(hours=9))
NOW = datetime(2026, 8, 10, 12, 0, tzinfo=KST)


def event(event_type: EventType, minutes_ago: int) -> Event:
    return Event(
        event_id=f"event-{event_type.value}-{minutes_ago}",
        resident_id="resident-001",
        device_id="device-001",
        event_type=event_type,
        occurred_at=NOW - timedelta(minutes=minutes_ago),
    )


class RiskAssessmentTest(unittest.TestCase):
    def test_recent_activity_is_normal(self) -> None:
        events = [
            event(EventType.MOTION_DETECTED, 20),
            event(EventType.GATEWAY_HEARTBEAT, 2),
        ]

        result = assess_risk(events, NOW)

        self.assertEqual(result.status, RiskStatus.NORMAL)
        self.assertEqual(result.inactive_minutes, 20)

    def test_long_inactivity_starts_resident_check(self) -> None:
        events = [
            event(EventType.REFRIGERATOR_DOOR_OPEN, 260),
            event(EventType.GATEWAY_HEARTBEAT, 2),
        ]

        result = assess_risk(events, NOW)

        self.assertEqual(result.status, RiskStatus.CHECKING_RESIDENT)

    def test_gateway_outage_is_not_treated_as_inactivity(self) -> None:
        events = [
            event(EventType.MOTION_DETECTED, 240),
            event(EventType.GATEWAY_HEARTBEAT, 60),
        ]

        result = assess_risk(events, NOW)

        self.assertEqual(result.status, RiskStatus.DEVICE_CHECK_REQUIRED)

    def test_away_schedule_suppresses_inactivity_check(self) -> None:
        events = [event(EventType.GATEWAY_HEARTBEAT, 2)]

        result = assess_risk(events, NOW, away_until=NOW + timedelta(hours=1))

        self.assertEqual(result.status, RiskStatus.AWAY)


if __name__ == "__main__":
    unittest.main()
