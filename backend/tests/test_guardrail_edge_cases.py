"""
tests/test_guardrail_edge_cases.py — Deep edge-case validation for RecoverAI guardrails and API health.
"""

import os
import sys
import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from policies.guardrails import RecoveryGuardrails, PolicyResult
from main import app


class MockPaymentRecord:
    def __init__(self, **kwargs):
        self.id = kwargs.get("id", "pay_edge_001")
        self.customer_id = kwargs.get("customer_id", "cust_edge_001")
        self.customer_name = kwargs.get("customer_name", "Edge Tester")
        self.amount = kwargs.get("amount", 2500)
        self.currency = kwargs.get("currency", "INR")
        self.payment_method = kwargs.get("payment_method", "upi")
        self.status = kwargs.get("status", "failed")
        self.failure_code = kwargs.get("failure_code", "BANK_TIMEOUT")
        self.failure_reason = kwargs.get("failure_reason", "Bank timeout")
        self.failure_category = kwargs.get("failure_category", "bank_timeout")
        self.attempt_count = kwargs.get("attempt_count", 0)
        self.recovery_status = kwargs.get("recovery_status", "pending")
        self.recovery_messages_sent = kwargs.get("recovery_messages_sent", 0)
        self.recovered_amount = kwargs.get("recovered_amount", 0)
        self.customer_success_rate = kwargs.get("customer_success_rate", 0.9)
        self.previous_successful_payments = kwargs.get("previous_successful_payments", 10)
        self.previous_failed_payments = kwargs.get("previous_failed_payments", 1)


class TestGuardrailsEdgeCases:
    def setup_method(self):
        self.guardrails = RecoveryGuardrails(retry_limit=3, message_limit=2, autonomous_amount_limit=10000.0)

    def test_max_attempts_exceeded_blocks_retry(self):
        payment = MockPaymentRecord(attempt_count=5)
        result = self.guardrails.can_retry(payment)
        assert isinstance(result, PolicyResult)
        assert result.allowed is False
        assert "exceeded" in result.reason.lower() or "limit" in result.reason.lower()

    def test_high_value_transaction_requires_escalation(self):
        # Payments exceeding autonomous_amount_limit must be flagged
        payment = MockPaymentRecord(amount=50000.0)
        result = self.guardrails.check_high_value(payment)
        assert result.allowed is False
        assert result.policy_name == "high_value_threshold"
        assert self.guardrails.must_escalate(payment) is True

    def test_repeated_failure_blocks_automated_actions(self):
        payment = MockPaymentRecord(attempt_count=4)
        result = self.guardrails.check_repeated_failure(payment)
        assert result.allowed is False
        assert result.policy_name == "repeated_failure"


class TestAPIHealthAndReadiness:
    def setup_method(self):
        self.client = TestClient(app)

    def test_health_endpoint_returns_200(self):
        response = self.client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert data["service"] == "RecoverAI"

    def test_readiness_endpoint_returns_200(self):
        response = self.client.get("/ready")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] in ["ready", "degraded"]
