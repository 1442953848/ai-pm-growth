from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from analyze import analyze_jd, render_report


ROOT = Path(__file__).resolve().parent


class JobAnalyzerTests(unittest.TestCase):
    def setUp(self):
        self.text = (ROOT / "examples" / "jd.txt").read_text(encoding="utf-8")
        self.profile = json.loads(
            (ROOT / "examples" / "profile.json").read_text(encoding="utf-8")
        )

    def test_detects_core_skills(self):
        result = analyze_jd(self.text, self.profile)
        self.assertTrue({"RAG", "SQL", "PRD", "安全合规"}.issubset(result["evidence"]))

    def test_reports_missing_skills(self):
        result = analyze_jd(self.text, self.profile)
        self.assertIn("RAG", result["missing"])

    def test_no_false_positive_on_unrelated_text(self):
        result = analyze_jd("负责办公室行政和访客登记。", self.profile)
        self.assertEqual(result["required_skill_count"], 0)
        self.assertEqual(result["coverage"], 0.0)

    def test_report_contains_limitations(self):
        result = analyze_jd(self.text, self.profile)
        report = render_report("测试岗位", self.text, self.profile, result)
        self.assertIn("不是录用概率", report)
        self.assertIn("必须人工复核", report)
        self.assertIn("## 输入 JD", report)

    def test_report_can_be_written(self):
        result = analyze_jd(self.text, self.profile)
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "report.md"
            target.write_text(
                render_report("测试岗位", self.text, self.profile, result),
                encoding="utf-8",
            )
            self.assertGreater(target.stat().st_size, 100)


if __name__ == "__main__":
    unittest.main()
