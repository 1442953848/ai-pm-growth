"""Run 30 deterministic variations of the payment workflow."""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

from agent import process_invoice


def main() -> int:
    cases = json.loads(Path("eval_cases.json").read_text(encoding="utf-8"))
    failures = []
    total = 0
    with tempfile.TemporaryDirectory() as temp:
        for index, case in enumerate(cases):
            for repeat in range(5):
                total += 1
                invoice = {
                    "invoice_id": f"INV-{index}-{repeat}",
                    "supplier_id": case["supplier"],
                    "department": "operations",
                    "amount": case["amount"],
                    "request_id": f"REQ-{index}-{repeat}",
                }
                result = process_invoice(
                    invoice,
                    state_path=Path(temp) / "state.json",
                )
                if result["status"] != case["expected"]:
                    failures.append((case["name"], result["status"]))
    print(f"cases={total} passed={total - len(failures)} failed={len(failures)}")
    for failure in failures:
        print("FAIL", failure)
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
