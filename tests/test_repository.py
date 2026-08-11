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


if __name__ == "__main__":
    unittest.main()
