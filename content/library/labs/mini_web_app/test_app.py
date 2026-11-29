from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient


class MiniWebTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        os.environ["MINI_WEB_DB"] = str(Path(cls.temp.name) / "app.db")
        from app import app

        cls.client = TestClient(app)
        cls.payload = {
            "jd": "负责需求分析、PRD、SQL 指标、RAG 知识库和权限评测。" * 2,
            "skills": ["需求分析", "PRD", "SQL", "Python"],
        }

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_home_loads(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("岗位匹配助手", response.text)

    def test_analyze_returns_gap(self):
        response = self.client.post("/api/analyze", json=self.payload)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertIn("SQL", response.json()["matched"])
        self.assertIn("RAG", response.json()["missing"])

    def test_same_idempotency_key_reuses_result(self):
        headers = {"Idempotency-Key": "same-request"}
        first = self.client.post("/api/analyze", json=self.payload, headers=headers)
        second = self.client.post("/api/analyze", json=self.payload, headers=headers)
        self.assertFalse(first.json()["reused"])
        self.assertTrue(second.json()["reused"])

    def test_short_input_is_rejected(self):
        response = self.client.post(
            "/api/analyze",
            json={"jd": "太短", "skills": ["SQL"]},
        )
        self.assertEqual(response.status_code, 422)

    def test_unmatched_input_is_rejected(self):
        response = self.client.post(
            "/api/analyze",
            json={
                "jd": "这个岗位只负责办公室行政和访客接待，不涉及相关技能。",
                "skills": ["SQL", "RAG"],
            },
        )
        self.assertEqual(response.status_code, 422)

    def test_history_persists(self):
        self.client.post("/api/analyze", json=self.payload)
        response = self.client.get("/api/runs")
        self.assertGreaterEqual(len(response.json()), 1)


if __name__ == "__main__":
    unittest.main()
