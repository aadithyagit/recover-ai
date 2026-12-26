"""Reproducible simulation comparing 4 recovery strategies on the same synthetic test cohort."""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from ml.recovery_model import generate_synthetic_training_cohort, get_recovery_model


def run_strategy_comparison(n_cohort: int = 400, seed: int = 123, amount_threshold: float = 10000.0) -> dict:
    """Compare Fixed Retry, Rule-Based, ML-Assisted, and AI+Deterministic Guardrails."""
    cohort = generate_synthetic_training_cohort(n=n_cohort, seed=seed)
    model = get_recovery_model()

    strategies = [
        "fixed_retry",
        "rule_based",
        "ml_assisted",
        "ai_with_guardrails",
    ]
    results = {}

    for strat in strategies:
        t0 = time.perf_counter()
        recovered_count = 0
        recovered_amount = 0.0
        total_amount = 0.0
        unnecessary_retries = 0
        messages_sent = 0
        escalations = 0
        guardrail_overrides = 0
        false_actions = 0

        for _, row in cohort.iterrows():
            amt = float(row["amount"])
            attempts = int(row["attempt_count"])
            cat = str(row["failure_category"])
            true_recoverable = int(row["recovered"]) == 1
            total_amount += amt

            pred = model.predict_payment(row.to_dict())
            prob = pred.probability

            if strat == "fixed_retry":
                action = "RETRY_PAYMENT"
                if not true_recoverable:
                    unnecessary_retries += 1
                    false_actions += 1
            elif strat == "rule_based":
                if attempts >= 3:
                    action = "STOP"
                elif cat in {"bank_timeout", "technical_error", "network_error"}:
                    action = "RETRY_PAYMENT"
                elif cat == "insufficient_funds":
                    action = "SEND_REMINDER"
                elif cat in {"authentication_failure", "payment_method_error"}:
                    action = "GENERATE_PAYMENT_LINK"
                else:
                    action = "ESCALATE"
                if action == "RETRY_PAYMENT" and not true_recoverable:
                    unnecessary_retries += 1
            elif strat == "ml_assisted":
                if prob >= 0.55 and attempts < 3:
                    action = "RETRY_PAYMENT"
                elif prob >= 0.35:
                    action = "GENERATE_PAYMENT_LINK"
                elif prob >= 0.25:
                    action = "SEND_REMINDER"
                else:
                    action = "STOP"
                if action == "RETRY_PAYMENT" and not true_recoverable:
                    unnecessary_retries += 1
            else:  # ai_with_guardrails
                if prob >= 0.52:
                    proposed = "RETRY_PAYMENT"
                elif cat == "insufficient_funds":
                    proposed = "SEND_REMINDER"
                elif prob >= 0.30:
                    proposed = "GENERATE_PAYMENT_LINK"
                else:
                    proposed = "STOP"

                # Deterministic guardrails ALWAYS override
                if amt > amount_threshold:
                    action = "ESCALATE"
                    if proposed != "ESCALATE":
                        guardrail_overrides += 1
                elif attempts >= 3 and proposed in {"RETRY_PAYMENT", "GENERATE_PAYMENT_LINK", "SEND_REMINDER"}:
                    action = "STOP"
                    guardrail_overrides += 1
                else:
                    action = proposed

                if action == "RETRY_PAYMENT" and not true_recoverable:
                    unnecessary_retries += 1

            # Simulated outcome strictly tied to synthetic ground-truth label
            if action == "SEND_REMINDER":
                messages_sent += 1
            if action == "ESCALATE":
                escalations += 1
                if amt <= amount_threshold and true_recoverable:
                    false_actions += 1
            if action in {"RETRY_PAYMENT", "GENERATE_PAYMENT_LINK", "SEND_REMINDER"} and true_recoverable:
                recovered_count += 1
                recovered_amount += amt

        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        results[strat] = {
            "cohort_size": n_cohort,
            "simulated_recovered_count": recovered_count,
            "simulated_recovery_rate_pct": round(recovered_count / n_cohort * 100.0, 2),
            "simulated_value_recovery_pct": round(recovered_amount / total_amount * 100.0, 2) if total_amount else 0.0,
            "unnecessary_retries": unnecessary_retries,
            "customer_messages_sent": messages_sent,
            "escalations": escalations,
            "guardrail_overrides": guardrail_overrides,
            "guardrail_intervention_rate_pct": round(guardrail_overrides / n_cohort * 100.0, 2),
            "false_action_rate_pct": round(false_actions / n_cohort * 100.0, 2),
            "total_latency_ms": round(elapsed_ms, 2),
            "mean_latency_ms_per_payment": round(elapsed_ms / n_cohort, 4),
        }

    return {
        "assumptions": (
            "SYNTHETIC SIMULATION ONLY (not real merchant revenue). Cohort n=400 generated with seed=123; "
            "high-value escalation threshold ₹10,000; retry cap 3. Fixed retry ignores caps to show baseline waste."
        ),
        "model_metrics": model.metrics,
        "strategies": results,
    }


if __name__ == "__main__":
    report = run_strategy_comparison()
    out_path = ROOT.parent / "docs" / "eval_results.json"
    out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
