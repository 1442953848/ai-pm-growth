"""Deterministic read-only tools for the payment workflow lab."""

from __future__ import annotations


BLOCKED_SUPPLIERS = {"S-BLOCKED"}
PAID_INVOICES: set[str] = set()


def get_supplier(supplier_id: str) -> dict:
    return {
        "supplier_id": supplier_id,
        "status": "blocked" if supplier_id in BLOCKED_SUPPLIERS else "active",
        "blacklist_reason": "合规黑名单" if supplier_id in BLOCKED_SUPPLIERS else None,
    }


def get_payment_history(invoice_id: str) -> dict:
    return {"invoice_id": invoice_id, "already_paid": invoice_id in PAID_INVOICES}


def get_budget(department: str) -> dict:
    budgets = {"finance": 200_000, "operations": 80_000, "engineering": 120_000}
    return {"department": department, "available": budgets.get(department, 0)}


def get_policy() -> dict:
    return {
        "auto_approve_limit": 50_000,
        "human_review_limit": 100_000,
        "blocked_supplier_action": "blocked",
    }


def mock_model_assessment(invoice: dict, *, fail: bool = False) -> dict:
    if fail:
        raise TimeoutError("mock model timeout")
    risk = "high" if invoice["amount"] >= 50_000 else "low"
    return {
        "risk": risk,
        "summary": "金额与供应商状态已由规则工具核验。",
        "confidence": 0.8,
    }
