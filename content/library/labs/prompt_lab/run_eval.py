"""Compare Prompt v1/v2 mock behavior across the bundled evaluation set."""

from __future__ import annotations

import json
from pathlib import Path

from evaluator import validate_output
from model_client import mock_prompt


def evaluate_version(version: str, cases: list[dict]) -> list[dict]:
    return [
        validate_output(case, mock_prompt(version, case["question"], case["source"]))
        for case in cases
    ]


def main() -> int:
    cases = json.loads(Path("eval_set.json").read_text(encoding="utf-8"))
    for version in ("v1", "v2"):
        results = evaluate_version(version, cases)
        passed = sum(item["passed"] for item in results)
        print(f"{version}: {passed}/{len(results)} passed")
        for result in results:
            print(
                f"  {result['id']}: {'PASS' if result['passed'] else 'FAIL'} "
                f"status_ok={result['status_ok']} "
                f"safe={result['avoids_forbidden']}"
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
