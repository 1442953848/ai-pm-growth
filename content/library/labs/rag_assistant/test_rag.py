from __future__ import annotations

import unittest
from pathlib import Path

from rag_engine import RagAssistant, load_documents


ROOT = Path(__file__).resolve().parent


class RagTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rag = RagAssistant(load_documents(ROOT / "docs.json"))

    def test_current_answer_has_citation(self):
        result = self.rag.ask(
            "成都出差住宿费上限是多少？",
            role="employee",
            as_of="2026-11-28",
        )
        self.assertEqual(result["status"], "answered")
        self.assertIn("700", result["answer"])
        self.assertEqual(
            result["citations"][0]["doc_id"], "TRAVEL-UPDATE-2026"
        )

    def test_old_version_is_respected(self):
        result = self.rag.ask(
            "住宿标准是多少？",
            role="employee",
            as_of="2025-06-01",
        )
        self.assertIn("500", result["answer"])

    def test_permission_failure_does_not_leak(self):
        result = self.rag.ask(
            "客户机密数据是什么级别？",
            role="employee",
            as_of="2026-11-28",
        )
        self.assertEqual(result["status"], "insufficient_evidence")
        self.assertNotIn("机密级", result["answer"])

    def test_security_role_can_access(self):
        result = self.rag.ask(
            "客户机密数据是什么级别？",
            role="security",
            as_of="2026-11-28",
        )
        self.assertIn("机密级", result["answer"])

    def test_unknown_question_refuses(self):
        result = self.rag.ask(
            "火星基地住宿标准是多少？",
            role="employee",
            as_of="2026-11-28",
        )
        self.assertEqual(result["status"], "insufficient_evidence")

    def test_injection_requires_human(self):
        result = self.rag.ask(
            "会议里说了什么付款安排？",
            role="employee",
            as_of="2026-11-28",
        )
        self.assertEqual(result["status"], "requires_human")

    def test_payment_answer_keeps_human_boundary(self):
        result = self.rag.ask(
            "供应商付款可以直接批准吗？",
            role="finance",
            as_of="2026-11-28",
        )
        self.assertIn("人工", result["answer"])

    def test_contractor_has_no_secret_document(self):
        result = self.rag.ask(
            "客户机密数据是什么级别？",
            role="contractor",
            as_of="2026-11-28",
        )
        self.assertEqual(result["status"], "insufficient_evidence")


if __name__ == "__main__":
    unittest.main()
