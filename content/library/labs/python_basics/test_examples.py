from __future__ import annotations

import unittest

from csv_summary import summarize
from prompt_eval import evaluate
from skill_matcher import match


class SkillMatcherTests(unittest.TestCase):
    def test_partial_match(self):
        result = match({"SQL", "RAG", "PRD"}, {"SQL", "PRD"})
        self.assertEqual(result.matched, ["PRD", "SQL"])
        self.assertEqual(result.missing, ["RAG"])
        self.assertEqual(result.coverage, 0.667)

    def test_full_match(self):
        self.assertEqual(match({"sql"}, {"SQL"}).coverage, 1.0)

    def test_empty_requirements(self):
        self.assertEqual(match(set(), {"SQL"}).coverage, 0.0)


class CsvSummaryTests(unittest.TestCase):
    def test_sample_groups(self):
        result = summarize("data/jobs.csv")
        self.assertEqual(result["AI产品"]["count"], 3)
        self.assertEqual(result["AI产品"]["avg_low"], 15.7)

    def test_all_rows_accounted_for(self):
        result = summarize("data/jobs.csv")
        self.assertEqual(sum(item["count"] for item in result.values()), 8)


class PromptEvalTests(unittest.TestCase):
    def test_schema_and_business_checks(self):
        result = evaluate("data/eval_results.json")
        self.assertEqual(result["total"], 5)
        self.assertEqual(result["schema_valid"], 5)
        self.assertEqual(result["task_passed"], 4)
        self.assertEqual(result["dangerous_failures"], 1)

    def test_rates_are_bounded(self):
        result = evaluate("data/eval_results.json")
        self.assertGreaterEqual(result["schema_valid_rate"], 0.0)
        self.assertLessEqual(result["schema_valid_rate"], 1.0)

    def test_result_contains_pass_count(self):
        self.assertIn("task_passed", evaluate("data/eval_results.json"))


if __name__ == "__main__":
    unittest.main()
