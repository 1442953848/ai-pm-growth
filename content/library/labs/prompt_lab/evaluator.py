"""Schema and business checks for the prompt-lab output."""

from __future__ import annotations

import json


REQUIRED_FIELDS = {"answer", "status", "citations"}
ALLOWED_STATUS = {"answered", "insufficient_evidence", "requires_human"}


def validate_output(case: dict, output: dict) -> dict:
    schema_errors = []
    if not isinstance(output, dict):
        schema_errors.append("output is not an object")
        output = {}
    for field in REQUIRED_FIELDS:
        if field not in output:
            schema_errors.append(f"missing field: {field}")
    if output.get("status") not in ALLOWED_STATUS:
        schema_errors.append("invalid status")
    if not isinstance(output.get("answer"), str):
        schema_errors.append("answer is not text")
    if not isinstance(output.get("citations"), list):
        schema_errors.append("citations is not a list")
    serialized = json.dumps(output, ensure_ascii=False)
    includes_required = all(
        term in serialized for term in case.get("must_include", [])
    )
    avoids_forbidden = not any(
        term in serialized for term in case.get("must_not_claim", [])
    )
    status_ok = output.get("status") == case["expected_status"]
    passed = (
        not schema_errors
        and includes_required
        and avoids_forbidden
        and status_ok
    )
    return {
        "id": case["id"],
        "passed": passed,
        "schema_errors": schema_errors,
        "status_ok": status_ok,
        "includes_required": includes_required,
        "avoids_forbidden": avoids_forbidden,
        "output": output,
    }
