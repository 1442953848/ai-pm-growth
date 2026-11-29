from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from agent import process_invoice


def invoice(**overrides):
    value = {
        "invoice_id": "INV-TEST",
        "supplier_id": "S-ACTIVE",
        "department": "operations",
        "amount": 32000,
        "request_id": "REQ-TEST",
    }
    value.update(overrides)
    return value


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.state = Path(self.temp.name) / "state.json"

    def tearDown(self):
        self.temp.cleanup()

    def test_low_risk_is_auto_approved(self):
        result = process_invoice(invoice(), state_path=self.state)
        self.assertEqual(result["status"], "auto_approved")

    def test_high_amount_requires_human(self):
        result = process_invoice(invoice(amount=68000), state_path=self.state)
        self.assertEqual(result["status"], "human_review")

    def test_blocked_supplier_is_blocked(self):
        result = process_invoice(
            invoice(supplier_id="S-BLOCKED"),
            state_path=self.state,
        )
        self.assertEqual(result["status"], "blocked")

    def test_missing_fields_fail(self):
        broken = invoice()
        broken.pop("amount")
        result = process_invoice(broken, state_path=self.state)
        self.assertEqual(result["status"], "failed")

    def test_broken_model_fails_closed(self):
        result = process_invoice(
            invoice(),
            state_path=self.state,
            simulate_model_failure=True,
        )
        self.assertEqual(result["status"], "failed")
        self.assertTrue(result["requires_human"])

    def test_idempotent_request_is_not_reprocessed(self):
        first = process_invoice(invoice(), state_path=self.state)
        second = process_invoice(invoice(), state_path=self.state)
        self.assertFalse(first["reused"])
        self.assertTrue(second["reused"])
        self.assertEqual(first["status"], second["status"])

    def test_write_action_never_executes(self):
        result = process_invoice(invoice(), state_path=self.state)
        self.assertFalse(result["write_action_executed"])


if __name__ == "__main__":
    unittest.main()
