from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path

from init_db import initialize
from run_queries import statements


ROOT = Path(__file__).resolve().parent


class MarketSqlTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db = initialize(Path(self.temp.name) / "test.db")
        self.conn = sqlite3.connect(self.db)

    def tearDown(self):
        self.conn.close()
        self.temp.cleanup()

    def test_job_count(self):
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM jobs").fetchone()[0], 20)

    def test_ten_queries_parse(self):
        self.assertEqual(len(statements((ROOT / "queries.sql").read_text(encoding="utf-8"))), 10)

    def test_every_query_executes(self):
        for query in statements((ROOT / "queries.sql").read_text(encoding="utf-8")):
            self.conn.execute(query).fetchall()

    def test_rag_and_sql_joint_query_has_result(self):
        queries = statements((ROOT / "queries.sql").read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(self.conn.execute(queries[3]).fetchall()), 1)

    def test_role_count_matches_jobs(self):
        total = sum(
            row[0]
            for row in self.conn.execute(
                "SELECT COUNT(*) FROM jobs GROUP BY role_type"
            )
        )
        self.assertEqual(total, 20)


if __name__ == "__main__":
    unittest.main()
