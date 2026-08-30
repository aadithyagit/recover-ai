"""Hard-coded safety guardrails that the AI agent CANNOT bypass."""
from dataclasses import dataclass
from typing import Optional


@dataclass
class PolicyResult:
    allowed: bool
    reason: str
    policy_name: str
    details: dict


class RecoveryGuardrails:
    """Deterministic policy enforcement layer.
    
    These rules are HARD-CODED and cannot be overridden by the LLM.
    They form the safety boundary between AI reasoning and financial actions.
    """

    def __init__(self, retry_limit=3, message_limit=2, autonomous_amount_limit=10000.0):
        self.retry_limit = retry_limit
        self.message_limit = message_limit
        self.autonomous_amount_limit = autonomous_amount_limit

    def check_all_policies(self, payment) -> PolicyResult:
        """Run all policy checks and return the first violation, or allow."""
        checks = [
            self.check_already_recovered,
            self.check_invalid_payment,
            self.check_retry_limit,
            self.check_message_limit,
            self.check_high_value,
            self.check_repeated_failure,
        ]
        for check in checks:
            result = check(payment)
            if not result.allowed:
                return result
        return PolicyResult(
            allowed=True,
            reason="All policy checks passed",
            policy_name="all_policies",
            details={"checks_passed": len(checks)},
        )

    def check_retry_limit(self, payment) -> PolicyResult:
        """Max 3 payment attempts."""
        attempts = getattr(payment, "attempt_count", 0) or 0
        if attempts >= self.retry_limit:
            return PolicyResult(
                allowed=False,
                reason=f"Retry limit reached ({attempts}/{self.retry_limit}). Cannot retry.",
                policy_name="retry_limit",
                details={"attempts": attempts, "limit": self.retry_limit},
            )
        return PolicyResult(allowed=True, reason="Retry permitted", policy_name="retry_limit",
                          details={"attempts": attempts, "limit": self.retry_limit})

    def check_message_limit(self, payment) -> PolicyResult:
        """Max 2 recovery messages per payment."""
        messages = getattr(payment, "recovery_messages_sent", 0) or 0
        if messages >= self.message_limit:
            return PolicyResult(
                allowed=False,
                reason=f"Message limit reached ({messages}/{self.message_limit}). Cannot send more messages.",
                policy_name="message_limit",
                details={"messages_sent": messages, "limit": self.message_limit},
            )
        return PolicyResult(allowed=True, reason="Message permitted", policy_name="message_limit",
                          details={"messages_sent": messages, "limit": self.message_limit})

    def check_high_value(self, payment) -> PolicyResult:
        """Payments above threshold require human approval."""
        amount = getattr(payment, "amount", 0) or 0
        if amount > self.autonomous_amount_limit:
            return PolicyResult(
                allowed=False,
                reason=f"Payment amount ₹{amount:,.2f} exceeds autonomous threshold ₹{self.autonomous_amount_limit:,.2f}. Human approval required.",
                policy_name="high_value_threshold",
                details={"amount": amount, "threshold": self.autonomous_amount_limit},
            )
        return PolicyResult(allowed=True, reason="Amount within autonomous limit", policy_name="high_value_threshold",
                          details={"amount": amount, "threshold": self.autonomous_amount_limit})

    def check_repeated_failure(self, payment) -> PolicyResult:
        """If payment failed 3+ times, stop."""
        attempts = getattr(payment, "attempt_count", 0) or 0
        if attempts >= 3:
            return PolicyResult(
                allowed=False,
                reason=f"Payment has failed {attempts} times. Stopping recovery to prevent further issues.",
                policy_name="repeated_failure",
                details={"failures": attempts},
            )
        return PolicyResult(allowed=True, reason="Failure count within limits", policy_name="repeated_failure",
                          details={"failures": attempts})

    def check_already_recovered(self, payment) -> PolicyResult:
        """If payment already succeeded, do nothing."""
        status = getattr(payment, "status", "")
        recovery_status = getattr(payment, "recovery_status", "")
        if status == "success" or recovery_status == "recovered":
            return PolicyResult(
                allowed=False,
                reason="Payment already recovered/successful. No action needed.",
                policy_name="already_recovered",
                details={"status": status, "recovery_status": recovery_status},
            )
        return PolicyResult(allowed=True, reason="Payment not yet recovered", policy_name="already_recovered",
                          details={"status": status, "recovery_status": recovery_status})

    def check_invalid_payment(self, payment) -> PolicyResult:
        """If payment data is incomplete or inconsistent, escalate."""
        if not payment:
            return PolicyResult(
                allowed=False,
                reason="Payment record is missing or null.",
                policy_name="invalid_payment",
                details={"error": "null_payment"},
            )
        pid = getattr(payment, "id", None)
        amount = getattr(payment, "amount", None)
        cid = getattr(payment, "customer_id", None)
        if not pid or amount is None or amount <= 0 or not cid:
            return PolicyResult(
                allowed=False,
                reason="Payment data is incomplete or invalid. Escalating for manual review.",
                policy_name="invalid_payment",
                details={"payment_id": pid, "amount": amount, "customer_id": cid},
            )
        return PolicyResult(allowed=True, reason="Payment data valid", policy_name="invalid_payment",
                          details={})

    def can_retry(self, payment) -> PolicyResult:
        """Specific check: can we retry this payment?"""
        # Check retry limit
        result = self.check_retry_limit(payment)
        if not result.allowed:
            return result
        # Check high value
        result = self.check_high_value(payment)
        if not result.allowed:
            return result
        # Check already recovered
        result = self.check_already_recovered(payment)
        if not result.allowed:
            return result
        return PolicyResult(allowed=True, reason="Retry permitted by all policies",
                          policy_name="can_retry", details={})

    def can_send_message(self, payment) -> PolicyResult:
        """Specific check: can we send a recovery message?"""
        result = self.check_message_limit(payment)
        if not result.allowed:
            return result
        result = self.check_already_recovered(payment)
        if not result.allowed:
            return result
        return PolicyResult(allowed=True, reason="Message permitted by all policies",
                          policy_name="can_send_message", details={})

    def must_escalate(self, payment) -> bool:
        """Check if this payment must be escalated to human."""
        amount = getattr(payment, "amount", 0) or 0
        if amount > self.autonomous_amount_limit:
            return True
        # Invalid data
        if not getattr(payment, "id", None) or not getattr(payment, "customer_id", None):
            return True
        return False
