"""Tests for async job queue, backoff/jitter, DLQ, idempotent tools, and all 8 event replay scenarios."""

import os
import sys
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database.db import Base
from database.models import Payment
from services.event_simulator import AVAILABLE_SCENARIOS, run_replay_scenario
from services.job_queue import compute_backoff_seconds, enqueue_recovery_job, execute_tool_idempotently, process_next_jobs


def _make_session():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    db = sessionmaker(bind=engine)()
    db.add(Payment(id="pay_q1", customer_id="c1", customer_name="Sim User", amount=1200.0, payment_method="upi", status="failed", failure_category="bank_timeout", recovery_status="pending"))
    db.commit()
    return db


def test_backoff_increases_with_bounded_jitter():
    d1 = compute_backoff_seconds(1, base_seconds=2.0, cap_seconds=60.0)
    d2 = compute_backoff_seconds(2, base_seconds=2.0, cap_seconds=60.0)
    d_cap = compute_backoff_seconds(10, base_seconds=2.0, cap_seconds=60.0)
    assert 2.0 <= d1 <= 2.5
    assert 4.0 <= d2 <= 5.0
    assert d_cap <= 75.0


def test_queue_idempotency_retry_and_dlq():
    db = _make_session()
    j1, created1 = enqueue_recovery_job(db, "pay_q1", idempotency_key="job-k1", max_attempts=2)
    j2, created2 = enqueue_recovery_job(db, "pay_q1", idempotency_key="job-k1", max_attempts=2)
    assert created1 is True and created2 is False
    assert j1.job_id == j2.job_id

    def always_fail(_job):
        raise RuntimeError("gateway 503")

    r1 = process_next_jobs(db, always_fail, ignore_schedule=True)
    assert r1["retried"] == 1
    r2 = process_next_jobs(db, always_fail, ignore_schedule=True)
    assert r2["dead_lettered"] == 1


def test_idempotent_tool_execution_prevents_double_retry():
    db = _make_session()
    calls = {"count": 0}

    def run_retry():
        calls["count"] += 1
        return {"ok": True}

    out1, dup1 = execute_tool_idempotently(db, "retry:pay_q1:1", "pay_q1", "retry_payment", run_retry)
    out2, dup2 = execute_tool_idempotently(db, "retry:pay_q1:1", "pay_q1", "retry_payment", run_retry)
    assert dup1 is False and dup2 is True
    assert out1 == out2
    assert calls["count"] == 1


def test_all_eight_replay_scenarios_pass():
    assert len(AVAILABLE_SCENARIOS) == 8
    for name in AVAILABLE_SCENARIOS:
        db = _make_session()
        res = run_replay_scenario(db, name, payment_id="pay_q1")
        assert res["passed"] is True, f"Scenario failed: {name} -> {res}"
