import sqlite3
import tempfile
import unittest
from pathlib import Path

from senior_care.repository import SQLiteRepository


class RepositoryTest(unittest.TestCase):
    def test_audit_log_indexes_are_initialized(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            database_path = Path(directory) / "test.db"
            SQLiteRepository(database_path).initialize()

            with sqlite3.connect(database_path) as connection:
                indexes = {
                    row[0]
                    for row in connection.execute(
                        "SELECT name FROM sqlite_schema "
                        "WHERE type = 'index' AND tbl_name = 'audit_logs'"
                    )
                }

        self.assertIn("idx_audit_logs_created_at", indexes)
        self.assertIn("idx_audit_logs_actor_created", indexes)

    def test_monitoring_indexes_are_initialized(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            database_path = Path(directory) / "test.db"
            SQLiteRepository(database_path).initialize()

            with sqlite3.connect(database_path) as connection:
                indexes = {
                    row[0]
                    for row in connection.execute(
                        "SELECT name FROM sqlite_schema "
                        "WHERE type = 'index' AND name LIKE 'idx_monitoring_%'"
                    )
                }
                query_plan = " ".join(
                    str(column)
                    for row in connection.execute(
                        "EXPLAIN QUERY PLAN "
                        "SELECT * FROM monitoring_runs "
                        "WHERE triggered_by = ? ORDER BY completed_at DESC LIMIT ?",
                        ("worker-seongbuk", 20),
                    )
                    for column in row
                )

        self.assertEqual(
            indexes,
            {
                "idx_monitoring_runs_actor_completed",
                "idx_monitoring_results_resident_created",
            },
        )
        self.assertIn("idx_monitoring_runs_actor_completed", query_plan)

    def test_escalation_deadline_index_is_initialized_and_used(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            database_path = Path(directory) / "test.db"
            SQLiteRepository(database_path).initialize()

            with sqlite3.connect(database_path) as connection:
                index_sql = connection.execute(
                    "SELECT sql FROM sqlite_schema "
                    "WHERE name = 'idx_escalation_attempts_pending_deadline'"
                ).fetchone()[0]
                query_plan = " ".join(
                    str(column)
                    for row in connection.execute(
                        "EXPLAIN QUERY PLAN "
                        "SELECT * FROM escalation_attempts "
                        "WHERE status = 'SENT' AND acknowledge_by <= ? ",
                        ("2026-08-10T12:30:00+09:00",),
                    )
                    for column in row
                )

        self.assertIn("WHERE status = 'SENT'", index_sql)
        self.assertIn("idx_escalation_attempts_pending_deadline", query_plan)

    def test_consent_history_index_is_initialized_and_used(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            database_path = Path(directory) / "test.db"
            SQLiteRepository(database_path).initialize()

            with sqlite3.connect(database_path) as connection:
                index_sql = connection.execute(
                    "SELECT sql FROM sqlite_schema "
                    "WHERE name = 'idx_consent_history_resident_changed'"
                ).fetchone()[0]
                query_plan = " ".join(
                    str(column)
                    for row in connection.execute(
                        "EXPLAIN QUERY PLAN "
                        "SELECT * FROM consent_history "
                        "WHERE resident_id = ? ORDER BY changed_at DESC",
                        ("resident-001",),
                    )
                    for column in row
                )

        self.assertIn("resident_id, changed_at DESC", index_sql)
        self.assertIn("idx_consent_history_resident_changed", query_plan)

    def test_operational_metric_indexes_are_initialized_and_used(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            database_path = Path(directory) / "test.db"
            SQLiteRepository(database_path).initialize()

            with sqlite3.connect(database_path) as connection:
                indexes = {
                    row[0]
                    for row in connection.execute(
                        "SELECT name FROM sqlite_schema WHERE type = 'index'"
                    )
                }
                event_plan = " ".join(
                    str(column)
                    for row in connection.execute(
                        "EXPLAIN QUERY PLAN SELECT COUNT(*) FROM events "
                        "WHERE resident_id = ? AND received_at >= ? AND received_at < ?",
                        ("resident-001", "2026-08-01", "2026-09-01"),
                    )
                    for column in row
                )
                incident_plan = " ".join(
                    str(column)
                    for row in connection.execute(
                        "EXPLAIN QUERY PLAN SELECT COUNT(*) FROM incidents "
                        "WHERE resident_id = ? AND created_at >= ? AND created_at < ?",
                        ("resident-001", "2026-08-01", "2026-09-01"),
                    )
                    for column in row
                )

        self.assertIn("idx_events_resident_received", indexes)
        self.assertIn("idx_incidents_resident_created", indexes)
        self.assertIn("idx_incident_responses_incident_type", indexes)
        self.assertIn("idx_events_resident_received", event_plan)
        self.assertIn("idx_incidents_resident_created", incident_plan)


if __name__ == "__main__":
    unittest.main()
