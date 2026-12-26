"""Controlled payment event replay & failure-mode simulator for RecoverAI."""

from __future__ import annotations

import json
import time
from typing import List, Optional

from sqlalchemy.orm import Session

from database.models import Payment, RecoveryJob
from services.job_queue import enqueue_recovery_job, execute_tool_idempotently, process_next_jobs
from services.security import compute_hmac_signature
from services.webhook_service import process_webhook


def _make_signed_payload(payment_id: str, event: str, amount_paise: int, created_at: int, secret: Optional[str] = None):
    body = json.dumps({
        "event": event,
        "created_at": created_at,
        "payload": {
            "payment": {
                "entity": {
                    "id": payment_id,
                    "amount": amount_paise,
                    "currency": "INR",
                    "method": "upi",
                    "error_code": "BANK_TIMEOUT",
                    "error_description": "Simulated transient gateway timeout",
                }
            }
        },
    }).encode("utf-8")
    sig = compute_hmac_signature(body, secret=secret)
    return body, sig


def run_replay_scenario(db: Session, scenario_name: str, payment_id: Optional[str] = None) -> dict:
    """Execute one of 8 controlled chaos/integrity scenarios against the real services."""
    now = int(time.time())
    target = (
        db.query(Payment).filter(Payment.id == payment_id).first()
        if payment_id
        else db.query(Payment).filter(Payment.status == "failed").first()
    )
    pid = target.id if target else "pay_sim_demo_001"
    amt_paise = int((target.amount if target else 1500.0) * 100)

    if scenario_name == "duplicate_webhook":
        body, sig = _make_signed_payload(pid, "payment.failed", amt_paise, now)
        eid = f"evt_dup_{pid}_{now}"
        first = process_webhook(db, body, sig, event_id_header=eid)
        second = process_webhook(db, body, sig, event_id_header=eid)
        return {"scenario": scenario_name, "passed": (not first["duplicate"]) and second["duplicate"], "first": first, "second": second}

    if scenario_name == "out_of_order_events":
        cap_body, cap_sig = _make_signed_payload(pid, "payment.captured", amt_paise, now)
        fail_body, fail_sig = _make_signed_payload(pid, "payment.failed", amt_paise, now - 10)
        cap_res = process_webhook(db, cap_body, cap_sig, event_id_header=f"evt_cap_{pid}_{now}")
        fail_res = process_webhook(db, fail_body, fail_sig, event_id_header=f"evt_latefail_{pid}_{now}")
        return {
            "scenario": scenario_name,
            "passed": fail_res["processing_status"] in {"ignored_out_of_order", "processed"},
            "captured": cap_res,
            "late_failure": fail_res,
        }

    if scenario_name == "delayed_event":
        body, sig = _make_signed_payload(pid, "payment.failed", amt_paise, now - 600)
        res = process_webhook(db, body, sig, event_id_header=f"evt_stale_{now}")
        return {"scenario": scenario_name, "passed": (not res["accepted"]) and res["status_code"] == 409, "result": res}

    if scenario_name == "invalid_signature":
        body, _ = _make_signed_payload(pid, "payment.captured", amt_paise, now)
        res = process_webhook(db, body, "bad_signature_deadbeef", event_id_header=f"evt_badsig_{now}")
        return {"scenario": scenario_name, "passed": (not res["accepted"]) and res["status_code"] == 401, "result": res}

    if scenario_name in {"network_failure", "temporary_gateway_failure"}:
        job, _ = enqueue_recovery_job(db, pid, idempotency_key=f"sim:{scenario_name}:{now}", max_attempts=3)
        calls = {"n": 0}

        def flaky_handler(_job: RecoveryJob):
            calls["n"] += 1
            if calls["n"] < 2:
                raise ConnectionError(f"Simulated {scenario_name}")
            return {"recovered": True, "attempt": calls["n"]}

        r1 = process_next_jobs(db, flaky_handler, ignore_schedule=True)
        r2 = process_next_jobs(db, flaky_handler, ignore_schedule=True)
        return {"scenario": scenario_name, "passed": r1["retried"] == 1 and r2["completed"] == 1, "run1": r1, "run2": r2}

    if scenario_name == "repeated_failure_dlq":
        job, _ = enqueue_recovery_job(db, pid, idempotency_key=f"sim:dlq:{now}", max_attempts=2)

        def always_fail(_job: RecoveryJob):
            raise RuntimeError("Simulated persistent gateway 503")

        process_next_jobs(db, always_fail, ignore_schedule=True)
        final_run = process_next_jobs(db, always_fail, ignore_schedule=True)
        return {"scenario": scenario_name, "passed": final_run["dead_lettered"] == 1, "result": final_run}

    if scenario_name == "worker_restart_idempotency":
        exec_key = f"tool:retry:{pid}:{now}"
        counter = {"runs": 0}

        def tool_fn():
            counter["runs"] += 1
            return {"status": "retry_sent", "run": counter["runs"]}

        first, dup1 = execute_tool_idempotently(db, exec_key, pid, "retry_payment", tool_fn)
        second, dup2 = execute_tool_idempotently(db, exec_key, pid, "retry_payment", tool_fn)
        return {
            "scenario": scenario_name,
            "passed": (not dup1) and dup2 and counter["runs"] == 1,
            "first": first,
            "second": second,
            "actual_tool_executions": counter["runs"],
        }

    raise ValueError(f"Unknown scenario '{scenario_name}'.")


AVAILABLE_SCENARIOS: List[str] = [
    "duplicate_webhook",
    "out_of_order_events",
    "delayed_event",
    "invalid_signature",
    "network_failure",
    "temporary_gateway_failure",
    "repeated_failure_dlq",
    "worker_restart_idempotency",
]
