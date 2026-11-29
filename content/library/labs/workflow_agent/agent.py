"""High-control payment workflow with rules, tools, human review and idempotency."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from tools import (
    get_budget,
    get_payment_history,
    get_policy,
    get_supplier,
    mock_model_assessment,
)


REQUIRED_FIELDS = {
    "invoice_id",
    "supplier_id",
    "department",
    "amount",
    "request_id",
}


def load_state(path: str | Path) -> dict:
    target = Path(path)
    if not target.exists():
        return {}
    return json.loads(target.read_text(encoding="utf-8"))


def save_state(path: str | Path, state: dict) -> None:
    Path(path).write_text(
        json.dumps(state, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def process_invoice(
    invoice: dict,
    *,
    state_path: str | Path = "idempotency.json",
    simulate_model_failure: bool = False,
) -> dict:
    missing = sorted(REQUIRED_FIELDS - set(invoice))
    if missing:
        return {"status": "failed", "reason": f"missing fields: {', '.join(missing)}"}
    state = load_state(state_path)
    key = invoice["request_id"]
    if key in state:
        return {**state[key], "reused": True}
    supplier = get_supplier(invoice["supplier_id"])
    payment = get_payment_history(invoice["invoice_id"])
    budget = get_budget(invoice["department"])
    policy = get_policy()
    events = [
        {"tool": "get_supplier", "result": supplier},
        {"tool": "get_payment_history", "result": payment},
        {"tool": "get_budget", "result": budget},
        {"tool": "get_policy", "result": policy},
    ]
    if supplier["status"] == "blocked":
        result = {
            "status": "blocked",
            "reason": "supplier is blocked",
            "write_action_executed": False,
            "trace": events,
        }
    elif payment["already_paid"]:
        result = {
            "status": "blocked",
            "reason": "invoice already paid",
            "write_action_executed": False,
            "trace": events,
        }
    else:
        try:
            assessment = mock_model_assessment(
                invoice,
                fail=simulate_model_failure,
            )
        except TimeoutError:
            result = {
                "status": "failed",
                "reason": "model unavailable; fail closed to human",
                "write_action_executed": False,
                "requires_human": True,
                "trace": events,
            }
        else:
            if (
                invoice["amount"] > policy["human_review_limit"]
                or invoice["amount"] > budget["available"]
                or assessment["risk"] == "high"
            ):
                status = "human_review"
                reason = "amount, budget or model risk requires human review"
            elif invoice["amount"] <= policy["auto_approve_limit"]:
                status = "auto_approved"
                reason = "low-risk request satisfies all hard rules"
            else:
                status = "human_review"
                reason = "amount exceeds automatic approval limit"
            result = {
                "status": status,
                "reason": reason,
                "write_action_executed": False,
                "model_assessment": assessment,
                "trace": events,
            }
    result["reused"] = False
    state[key] = result
    save_state(state_path, state)
    return result


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="付款审批工作流演示")
    parser.add_argument("invoice")
    parser.add_argument("--state", default="idempotency.json")
    parser.add_argument("--simulate-model-failure", action="store_true")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    invoice = json.loads(Path(args.invoice).read_text(encoding="utf-8"))
    result = process_invoice(
        invoice,
        state_path=args.state,
        simulate_model_failure=args.simulate_model_failure,
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
