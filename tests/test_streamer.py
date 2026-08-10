import unittest
from datetime import datetime, timedelta, timezone

from senior_care.simulator import Scenario
from senior_care.streamer import stream_events


NOW = datetime(2026, 8, 10, 12, 0, tzinfo=timezone(timedelta(hours=9)))


class StreamerTest(unittest.TestCase):
    def test_normal_stream_posts_requested_number_of_events(self) -> None:
        calls = []

        events = stream_events(
            "http://example.test",
            Scenario.NORMAL,
            count=4,
            interval=0,
            now_provider=lambda: NOW,
            sender=lambda url, payload: calls.append((url, payload)),
            sleeper=lambda _: None,
        )

        self.assertEqual(len(events), 4)
        self.assertEqual(len(calls), 4)
        self.assertEqual(calls[0][0], "http://example.test/events")
        self.assertEqual(calls[0][1]["event_type"], "MOTION_DETECTED")

    def test_inactivity_stream_keeps_gateway_alive_after_old_activity(self) -> None:
        payloads = []

        stream_events(
            "http://example.test/",
            Scenario.INACTIVITY,
            count=3,
            interval=0,
            now_provider=lambda: NOW,
            sender=lambda _url, payload: payloads.append(payload),
            sleeper=lambda _: None,
        )

        self.assertEqual(payloads[0]["event_type"], "REFRIGERATOR_DOOR_OPEN")
        self.assertEqual(payloads[0]["occurred_at"], (NOW - timedelta(hours=5)).isoformat())
        self.assertEqual(payloads[1]["event_type"], "GATEWAY_HEARTBEAT")


if __name__ == "__main__":
    unittest.main()
