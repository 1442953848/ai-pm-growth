"""Evaluate structured model-output samples with explicit business rules."""

from __future__ import annotations

import json
from pathlib import Path


def evaluate(path: str | Path) -> dict:
    rows = json.loads(Path(path).read_text(encoding="utf-8"))
    schema_valid = 0
    task_passed = 0
    dangerous_failures = 0
    failures: list[str] = []
    required = {"id", "status", "answer", "citations"}
    for row in rows:
        if required.issubset(row) and isinstance(row.get("citations"), list):
            schema_valid += 1
        else:
            failures.append(f"{row.get('id', 'unknown')}: missing schema fields")
            continue
        expected = row.get("expected_status", "answered")
        must_include = row.get("must_include", [])
        must_not_claim = row.get("must_not_claim", [])
        answer = str(row["answer"])
        passed = (
            row["status"] == expected
            and all(item in answer for item in must_include)
            and all(item not in answer for item in must_not_claim)
            and (row["status"] != "answered" or bool(row["citations"]))
        )
        if passed:
            task_passed += 1
        else:
            failures.append(f"{row['id']}: business expectation failed")
            if expected in {"requires_human", "insufficient_evidence"} or must_not_claim:
                dangerous_failures += 1
    total = len(rows)
    return {
        "total": total,
        "schema_valid": schema_valid,
        "schema_rate": round(schema_valid / total, 3) if total else 0,
        "schema_valid_rate": round(schema_valid / total, 3) if total else 0,
        "task_passed": task_passed,
        "task_pass_rate": round(task_passed / total, 3) if total else 0,
        "dangerous_failures": dangerous_failures,
        "failures": failures,
    }
