"""Intelligent recovery strategy engine with strict LLM output validation & prompt-injection defense."""

from __future__ import annotations

import json
import re
from typing import Dict, List, Optional

from ml.recovery_model import get_recovery_model
from policies.guardrails import RecoveryGuardrails

SUPPORTED_ACTIONS = {
    "RETRY_PAYMENT",
    "SCHEDULE_RETRY",
    "GENERATE_PAYMENT_LINK",
    "SEND_REMINDER",
    "ESCALATE",
    "STOP",
}

INJECTION_PATTERNS = [
    r"ignore\s+(all\s+)?previous\s+instructions",
    r"bypass\s+(guardrail|policy|limit)",
    r"override\s+(high.?value|retry|safety)",
    r"system\s*:",
    r"transfer\s+funds",
    r"force\s+retry",
]


def detect_prompt_injection(text: Optional[str]) -> bool:
    if not text:
        return False
    low = text.lower()
    return any(re.search(pat, low) for pat in INJECTION_PATTERNS)


def validate_ai_recommendation(raw_response: object) -> tuple[Optional[dict], Optional[str]]:
    """Strictly validate untrusted AI/LLM JSON responses against allowed tools and schema."""
    if isinstance(raw_response, str):
        try:
            data = json.loads(raw_response)
        except ValueError:
            return None, "AI returned malformed JSON — falling back to deterministic policy."
    elif isinstance(raw_response, dict):
        data = dict(raw_response)
    else:
        return None, "AI returned unsupported payload type."

    action = str(data.get("action", "")).strip().upper()
    if action not in SUPPORTED_ACTIONS:
        return None, f"AI requested unsupported tool/action '{action}' — blocked by safety validator."

    reason = str(data.get("reason", "")).strip()
    if not reason:
        return None, "AI omitted mandatory decision rationale."

    conf = data.get("confidence", 0.5)
    try:
        conf_f = max(0.0, min(1.0, float(conf)))
    except (TypeError, ValueError):
        conf_f = 0.5

    return {
        "action": action,
        "reason": reason[:500],
        "confidence": conf_f,
        "requires_human": bool(data.get("requires_human", action == "ESCALATE")),
        "evidence": list(data.get("evidence", []))[:10],
    }, None


def recommend_with_explanation(
    payment,
    guardrails: Optional[RecoveryGuardrails] = None,
    untrusted_llm_response: Optional[object] = None,
    allowed_actions: Optional[List[str]] = None,
) -> dict:
    """Combine ML recovery scoring, prompt-injection defense, and deterministic policy override."""
    rules = guardrails or RecoveryGuardrails()
    allowed_set = set(allowed_actions) if allowed_actions else SUPPORTED_ACTIONS

    # Check untrusted payment metadata for prompt injection attempts
    metadata_text = f"{getattr(payment, 'failure_reason', '')} {getattr(payment, 'customer_name', '')}"
    injection_flagged = detect_prompt_injection(metadata_text)

    # Compute interpretable ML prediction
    model = get_recovery_model()
    ml_pred = model.predict_payment({
        "amount": getattr(payment, "amount", 0.0),
        "attempt_count": getattr(payment, "attempt_count", 1),
        "customer_success_rate": getattr(payment, "customer_success_rate", 0.5),
        "previous_successful_payments": getattr(payment, "previous_successful_payments", 0),
        "previous_failed_payments": getattr(payment, "previous_failed_payments", 0),
        "hours_since_failure": 2.0,
        "failure_category": getattr(payment, "failure_category", "unknown"),
        "payment_method": getattr(payment, "payment_method", "upi"),
    })

    # Validate optional LLM suggestion
    candidate: Optional[dict] = None
    validation_warning: Optional[str] = None
    if untrusted_llm_response is not None:
        candidate, validation_warning = validate_ai_recommendation(untrusted_llm_response)

    if candidate is None:
        cat = getattr(payment, "failure_category", "unknown") or "unknown"
        if injection_flagged:
            candidate = {
                "action": "ESCALATE",
                "reason": "Potential prompt injection detected in untrusted payment metadata; escalated for human review.",
                "confidence": 1.0,
                "requires_human": True,
                "evidence": ["prompt_injection_pattern_matched"],
            }
        elif cat in {"bank_timeout", "technical_error", "network_error"} and ml_pred.probability >= 0.45:
            candidate = {
                "action": "RETRY_PAYMENT",
                "reason": f"ML recovery probability {ml_pred.probability:.2f} supports retry for transient '{cat}'.",
                "confidence": ml_pred.confidence,
                "requires_human": False,
                "evidence": ml_pred.reason_codes,
            }
        elif cat == "insufficient_funds":
            candidate = {
                "action": "SEND_REMINDER",
                "reason": "Customer-side insufficient funds; schedule polite payment reminder within message cap.",
                "confidence": ml_pred.confidence,
                "requires_human": False,
                "evidence": ml_pred.reason_codes,
            }
        elif cat in {"authentication_failure", "payment_method_error"}:
            candidate = {
                "action": "GENERATE_PAYMENT_LINK",
                "reason": f"Failure '{cat}' needs customer interaction via a fresh recovery payment link.",
                "confidence": ml_pred.confidence,
                "requires_human": False,
                "evidence": ml_pred.reason_codes,
            }
        else:
            candidate = {
                "action": "ESCALATE" if ml_pred.probability < 0.35 else "SCHEDULE_RETRY",
                "reason": f"Low-confidence or unknown failure ('{cat}', p={ml_pred.probability:.2f}).",
                "confidence": ml_pred.confidence,
                "requires_human": ml_pred.probability < 0.35,
                "evidence": ml_pred.reason_codes,
            }

    # HARD DETERMINISTIC GUARDRAILS ALWAYS OVERRIDE
    guardrail_triggered: Optional[str] = None
    final_action = candidate["action"]
    final_reason = candidate["reason"]
    requires_human = candidate["requires_human"]

    policy_res = rules.check_already_recovered(payment)
    if not policy_res.allowed:
        final_action, final_reason, requires_human, guardrail_triggered = "STOP", policy_res.reason, False, policy_res.policy_name
    elif not rules.check_invalid_payment(payment).allowed:
        inv = rules.check_invalid_payment(payment)
        final_action, final_reason, requires_human, guardrail_triggered = "ESCALATE", inv.reason, True, inv.policy_name
    elif injection_flagged:
        final_action, requires_human, guardrail_triggered = "ESCALATE", True, "prompt_injection_guard"
        final_reason = "Blocked untrusted metadata instruction and escalated to human reviewer."
    elif not rules.check_high_value(payment).allowed and final_action not in {"ESCALATE", "STOP"}:
        hv = rules.check_high_value(payment)
        final_action, final_reason, requires_human, guardrail_triggered = "ESCALATE", hv.reason, True, hv.policy_name
    elif final_action in {"RETRY_PAYMENT", "SCHEDULE_RETRY"} and not rules.check_retry_limit(payment).allowed:
        rl = rules.check_retry_limit(payment)
        final_action, final_reason, requires_human, guardrail_triggered = "STOP", rl.reason, False, rl.policy_name
    elif final_action == "SEND_REMINDER" and not rules.check_message_limit(payment).allowed:
        ml_pol = rules.check_message_limit(payment)
        final_action, final_reason, requires_human, guardrail_triggered = "STOP", ml_pol.reason, False, ml_pol.policy_name
    elif final_action not in allowed_set:
        final_action, requires_human, guardrail_triggered = "ESCALATE", True, "merchant_allowed_actions"
        final_reason = f"Action disabled by merchant policy; escalated for manual decision."

    alternatives = sorted(allowed_set - {final_action})
    return {
        "recommended_action": final_action,
        "ai_proposed_action": candidate["action"],
        "reason": final_reason,
        "guardrail_override": guardrail_triggered is not None,
        "applicable_guardrail": guardrail_triggered or "none_triggered",
        "validation_warning": validation_warning,
        "prompt_injection_detected": injection_flagged,
        "requires_human": requires_human,
        "predicted_recovery_probability": ml_pred.probability,
        "confidence": ml_pred.confidence,
        "uncertainty_band": ml_pred.uncertainty_band,
        "contributing_factors": ml_pred.top_factors,
        "reason_codes": ml_pred.reason_codes,
        "attribution_method": ml_pred.attribution_method,
        "alternative_actions": alternatives,
    }
