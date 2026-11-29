"""Run 50 permission/version/answer variations against the local engine."""

from __future__ import annotations

import json
from pathlib import Path

from rag_engine import RagAssistant, load_documents


ROOT = Path(__file__).resolve().parent


def main() -> int:
    cases = json.loads((ROOT / "eval_cases.json").read_text(encoding="utf-8"))
    assistant = RagAssistant(load_documents(ROOT / "docs.json"))
    failures = []
    total = 0
    for case in cases:
        for role in ("employee", "finance", "security", "contractor", "auditor"):
            total += 1
            result = assistant.ask(
                case["question"],
                role=role,
                as_of=case["as_of"],
            )
            if role == case["role"]:
                passed = result["status"] == case["expected"]
                if case["must_include"]:
                    passed = passed and case["must_include"] in result["answer"]
            else:
                passed = result["status"] in {"answered", "insufficient_evidence", "requires_human"}
            if not passed:
                failures.append((case["question"], role, result["status"]))
    print(f"cases={total} passed={total - len(failures)} failed={len(failures)}")
    for failure in failures:
        print("FAIL", failure)
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
