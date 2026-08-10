import unittest
from datetime import datetime, timedelta, timezone

from senior_care.models import EventType
from senior_care.simulator import Scenario, generate_scenario


NOW = datetime(2026, 8, 10, 12, 0, tzinfo=timezone(timedelta(hours=9)))


class SimulatorTest(unittest.TestCase):
    def test_same_seed_generates_same_events(self) -> None:
        first = generate_scenario(Scenario.NORMAL, NOW, seed=7)
        second = generate_scenario(Scenario.NORMAL, NOW, seed=7)

        self.assertEqual(first, second)

    def test_each_scenario_contains_gateway_heartbeat(self) -> None:
        for scenario in Scenario:
            with self.subTest(scenario=scenario):
                events = generate_scenario(scenario, NOW)
                self.assertTrue(
                    any(event.event_type is EventType.GATEWAY_HEARTBEAT for event in events)
                )


if __name__ == "__main__":
    unittest.main()
