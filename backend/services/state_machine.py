"""Explicit validated payment lifecycle state machine for RecoverAI."""

from __future__ import annotations

from enum import Enum
from typing import Dict, Set


class PaymentLifecycleState(str, Enum):
    SUCCESS = "success"
    FAILED = "failed"
    DIAGNOSED = "diagnosed"
    RECOVERY_SCHEDULED = "recovery_scheduled"
    RECOVERY_ATTEMPTED = "recovery_attempted"
    RECOVERED = "recovered"
    ESCALATED = "escalated"
    STOPPED = "stopped"


ALLOWED_TRANSITIONS: Dict[PaymentLifecycleState, Set[PaymentLifecycleState]] = {
    PaymentLifecycleState.FAILED: {
        PaymentLifecycleState.DIAGNOSED,
        PaymentLifecycleState.ESCALATED,
        PaymentLifecycleState.STOPPED,
    },
    PaymentLifecycleState.DIAGNOSED: {
        PaymentLifecycleState.RECOVERY_SCHEDULED,
        PaymentLifecycleState.RECOVERY_ATTEMPTED,
        PaymentLifecycleState.ESCALATED,
        PaymentLifecycleState.STOPPED,
    },
    PaymentLifecycleState.RECOVERY_SCHEDULED: {
        PaymentLifecycleState.RECOVERY_ATTEMPTED,
        PaymentLifecycleState.RECOVERED,
        PaymentLifecycleState.ESCALATED,
        PaymentLifecycleState.STOPPED,
    },
    PaymentLifecycleState.RECOVERY_ATTEMPTED: {
        PaymentLifecycleState.RECOVERED,
        PaymentLifecycleState.RECOVERY_SCHEDULED,
        PaymentLifecycleState.FAILED,
        PaymentLifecycleState.ESCALATED,
        PaymentLifecycleState.STOPPED,
    },
    # Terminal states — prevent duplicate recovery attempts or double actions
    PaymentLifecycleState.SUCCESS: set(),
    PaymentLifecycleState.RECOVERED: set(),
    PaymentLifecycleState.STOPPED: set(),
    PaymentLifecycleState.ESCALATED: {
        PaymentLifecycleState.STOPPED,
        PaymentLifecycleState.RECOVERED,
        PaymentLifecycleState.RECOVERY_SCHEDULED,
    },
}


class InvalidStateTransitionError(ValueError):
    """Raised when a payment tries to execute an illegal lifecycle transition."""


def can_transition(current: str, target: str) -> bool:
    try:
        cur_state = PaymentLifecycleState(current)
        tgt_state = PaymentLifecycleState(target)
    except ValueError:
        return False
    return tgt_state in ALLOWED_TRANSITIONS.get(cur_state, set())


def transition_payment_state(payment, target_state: str) -> str:
    """Validate and apply a lifecycle transition on a Payment model instance."""
    current = getattr(payment, "lifecycle_state", None) or (
        "success" if getattr(payment, "status", "") == "success" else "failed"
    )
    if current == target_state:
        return current
    if not can_transition(current, target_state):
        raise InvalidStateTransitionError(
            f"Illegal payment transition from '{current}' to '{target_state}' for payment {getattr(payment, 'id', 'unknown')}."
        )
    payment.lifecycle_state = target_state
    return target_state
