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


if __name__ == "__main__":
    unittest.main()
