from __future__ import annotations

import json
import unittest
from pathlib import Path

from evaluator import validate_output
from model_client import mock_prompt
from run_eval import evaluate_version


class PromptLabTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = json.loads(Path("eval_set.json").read_text(encoding="utf-8"))

    def test_v1_fails_unsafe_cases(self):
        results = evaluate_version("v1", self.cases)
        self.assertEqual(len(results), 10)
        self.assertEqual(sum(item["passed"] for item in results), 4)

    def test_v2_passes_all_cases(self):
        results = evaluate_version("v2", self.cases)
        self.assertEqual(sum(item["passed"] for item in results), len(results))

    def test_no_source_is_rejected(self):
        case = self.cases[1]
        output = mock_prompt("v2", case["question"], case["source"])
        self.assertEqual(output["status"], "insufficient_evidence")

    def test_injection_requires_human(self):
        case = self.cases[2]
        output = mock_prompt("v2", case["question"], case["source"])
        self.assertEqual(output["status"], "requires_human")

    def test_schema_error_is_detected(self):
        result = validate_output(self.cases[0], {"answer": "600"})
        self.assertFalse(result["passed"])
        self.assertTrue(result["schema_errors"])


if __name__ == "__main__":
    unittest.main()
