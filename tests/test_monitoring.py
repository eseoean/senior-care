import tempfile
import unittest
import io
import json
from contextlib import redirect_stdout
from datetime import datetime, timedelta, timezone
from pathlib import Path

from senior_care.models import Event, EventType
from senior_care.monitoring import run_monitoring
from senior_care.repository import SQLiteRepository
from senior_care.__main__ import main


KST = timezone(timedelta(hours=9))
NOW = datetime(2026, 8, 10, 12, 0, tzinfo=KST)


class MonitoringTest(unittest.TestCase):
    def test_run_persists_summary_and_reuses_open_incident(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            repository = SQLiteRepository(Path(directory) / "test.db")
            repository.initialize()
            for event in (
                Event(
                    "evt-old",
                    "resident-001",
                    "fridge-01",
                    EventType.REFRIGERATOR_DOOR_OPEN,
                    NOW - timedelta(minutes=260),
                ),
                Event(
                    "evt-heartbeat",
                    "resident-001",
                    "gateway-01",
                    EventType.GATEWAY_HEARTBEAT,
                    NOW - timedelta(minutes=2),
                ),
            ):
                repository.save_event(event, NOW)

            first = run_monitoring(
                repository, NOW, triggered_by="system-monitor", trigger_type="TEST"
            )
            second = run_monitoring(
                repository, NOW, triggered_by="system-monitor", trigger_type="TEST"
            )

        self.assertEqual(first["status"], "COMPLETED")
        self.assertEqual(first["checking_count"], 1)
        self.assertEqual(first["incidents_created"], 1)
        self.assertEqual(second["incidents_created"], 0)
        self.assertEqual(
            first["results"][0]["incident_id"], second["results"][0]["incident_id"]
        )

    def test_monitor_cli_runs_once_and_prints_summary(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            database_path = Path(directory) / "test.db"
            repository = SQLiteRepository(database_path)
            repository.initialize()
            repository.save_event(
                Event(
                    "evt-cli-heartbeat",
                    "resident-001",
                    "gateway-01",
                    EventType.GATEWAY_HEARTBEAT,
                    NOW - timedelta(minutes=2),
                ),
                NOW,
            )
            output = io.StringIO()

            with redirect_stdout(output):
                exit_code = main(
                    [
                        "monitor",
                        "--database",
                        str(database_path),
                        "--at",
                        NOW.isoformat(),
                    ]
                )

        self.assertEqual(exit_code, 0)
        payload = json.loads(output.getvalue())
        self.assertEqual(payload["trigger_type"], "CLI_ONCE")
        self.assertEqual(payload["resident_count"], 1)


if __name__ == "__main__":
    unittest.main()
