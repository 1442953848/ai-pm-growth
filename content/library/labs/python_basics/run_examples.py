"""Run all three beginner Python examples."""

from __future__ import annotations

import json
from pathlib import Path

from csv_summary import summarize
from prompt_eval import evaluate
from skill_matcher import match


ROOT = Path(__file__).resolve().parent


def main() -> int:
    print("1. skill matcher")
    print(json.dumps(match({"SQL", "RAG", "PRD"}, {"SQL", "PRD"}), ensure_ascii=False, indent=2))
    print("\n2. CSV salary summary")
    print(json.dumps(summarize(ROOT / "data" / "jobs.csv"), ensure_ascii=False, indent=2))
    print("\n3. Prompt evaluation")
    print(json.dumps(evaluate(ROOT / "data" / "eval_results.json"), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
