import unittest
from datetime import datetime, timedelta, timezone

from senior_care.models import Event, EventType
from senior_care.patterns import PatternConfidence, PatternStatus, analyze_pattern


KST = timezone(timedelta(hours=9))
NOW = datetime(2026, 8, 10, 12, 0, tzinfo=KST)


def activity(event_id: str, occurred_at: datetime) -> Event:
    return Event(
        event_id=event_id,
        resident_id="resident-001",
        device_id="motion-01",
        event_type=EventType.MOTION_DETECTED,
        occurred_at=occurred_at,
    )


class PatternBaselineTest(unittest.TestCase):
    def test_builds_medium_confidence_baseline_from_seven_days(self) -> None:
        events = []
        for day in range(1, 8):
            date = NOW - timedelta(days=day)
            events.extend(
                [
                    activity(f"{day}-1", date.replace(hour=8, minute=0)),
                    activity(f"{day}-2", date.replace(hour=10, minute=0)),
                    activity(f"{day}-3", date.replace(hour=12, minute=0)),
                ]
            )
        events.append(activity("today", NOW.replace(hour=9, minute=0)))

        result = analyze_pattern(events, NOW)

        self.assertEqual(result.status, PatternStatus.WITHIN_PATTERN)
        self.assertEqual(result.confidence, PatternConfidence.MEDIUM)
        self.assertEqual(result.typical_first_activity, "08:00")
        self.assertEqual(result.typical_gap_minutes, 120)
        self.assertEqual(result.personalized_observe_after_minutes, 240)

    def test_detects_deviation_from_personal_gap(self) -> None:
        events = []
        for day in range(1, 8):
            date = NOW - timedelta(days=day)
            events.extend(
                [
                    activity(f"{day}-1", date.replace(hour=8, minute=0)),
                    activity(f"{day}-2", date.replace(hour=9, minute=0)),
                ]
            )
        events.append(activity("today", NOW.replace(hour=8, minute=0)))

        result = analyze_pattern(events, NOW)

        self.assertEqual(result.status, PatternStatus.DEVIATION)
        self.assertEqual(result.personalized_observe_after_minutes, 120)
        self.assertEqual(result.deviation_minutes, 120)

    def test_requires_three_historical_days(self) -> None:
        result = analyze_pattern(
            [activity("yesterday", NOW - timedelta(days=1))], NOW
        )

        self.assertEqual(result.status, PatternStatus.INSUFFICIENT_DATA)
        self.assertEqual(result.confidence, PatternConfidence.INSUFFICIENT)


if __name__ == "__main__":
    unittest.main()
