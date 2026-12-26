"""Tests for Razorpay HMAC webhooks, replay protection, idempotency, state machine, and SHA-256 audit chain."""

import json
import os
import sys
import time
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database.db import Base
from database.models import AuditEvent, Payment
from services.audit_chain import append_chained_audit_event, verify_audit_chain
from services.security import compute_hmac_signature
from services.state_machine import InvalidStateTransitionError, transition_payment_state
from services.webhook_service import process_webhook


def _make_session():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    return sessionmaker(bind=engine)()


def _signed_event(payment_id: str, event: str, created_at: int, amount_paise: int = 150000, secret: str = "sec"):
    body = json.dumps({
        "event": event,
        "created_at": created_at,
        "payload": {"payment": {"entity": {"id": payment_id, "amount": amount_paise, "currency": "INR", "method": "upi"}}},
    }).encode("utf-8")
    return body, compute_hmac_signature(body, secret=secret)


def test_webhook_hmac_verification_and_replay_protection():
    db = _make_session()
    db.add(Payment(id="pay_w1", customer_id="c1", customer_name="Test", amount=1500.0, payment_method="upi", status="failed", recovery_status="pending"))
    db.commit()

    now = int(time.time())
    body, sig = _signed_event("pay_w1", "payment.failed", now, secret="test_sec")

    # Invalid signature rejected
    bad = process_webhook(db, body, "invalid_sig", secret="test_sec")
    assert bad["accepted"] is False and bad["status_code"] == 401

    # Stale timestamp rejected (replay protection)
    stale_body, stale_sig = _signed_event("pay_w1", "payment.failed", now - 600, secret="test_sec")
    stale = process_webhook(db, stale_body, stale_sig, secret="test_sec")
    assert stale["accepted"] is False and stale["status_code"] == 409

    # Valid event accepted, duplicate deduplicated
    ok1 = process_webhook(db, body, sig, event_id_header="evt_1", secret="test_sec")
    assert ok1["accepted"] is True and ok1["duplicate"] is False
    ok2 = process_webhook(db, body, sig, event_id_header="evt_1", secret="test_sec")
    assert ok2["accepted"] is True and ok2["duplicate"] is True


def test_out_of_order_failure_cannot_revert_recovered_payment():
    db = _make_session()
    db.add(Payment(id="pay_o1", customer_id="c1", customer_name="Test", amount=2000.0, payment_method="card", status="failed", recovery_status="pending"))
    db.commit()
    now = int(time.time())

    cap_b, cap_s = _signed_event("pay_o1", "payment.captured", now, secret="s")
    assert process_webhook(db, cap_b, cap_s, event_id_header="evt_cap", secret="s")["processing_status"] == "recovered_by_webhook"

    fail_b, fail_s = _signed_event("pay_o1", "payment.failed", now - 5, secret="s")
    res = process_webhook(db, fail_b, fail_s, event_id_header="evt_fail", secret="s")
    assert res["processing_status"] == "ignored_out_of_order"
    db.refresh(db.query(Payment).filter(Payment.id == "pay_o1").first())
    assert db.query(Payment).filter(Payment.id == "pay_o1").first().status == "success"


def test_sha256_hash_chain_and_tamper_detection():
    db = _make_session()
    append_chained_audit_event(db, "pay_1", "ANALYZE", reason="Initial check", amount=500.0)
    append_chained_audit_event(db, "pay_1", "RETRY", reason="Transient timeout", amount=500.0)
    assert verify_audit_chain(db)["valid"] is True

    # Tamper with event #1 amount
    ev = db.query(AuditEvent).order_by(AuditEvent.id.asc()).first()
    ev.amount = 99999.0
    db.commit()
    ver = verify_audit_chain(db)
    assert ver["valid"] is False
    assert ver["broken_at_id"] == ev.id


def test_payment_lifecycle_state_machine():
    p = Payment(id="pay_sm1", customer_id="c1", customer_name="T", amount=500.0, payment_method="upi", status="failed", lifecycle_state="failed")
    assert transition_payment_state(p, "diagnosed") == "diagnosed"
    assert transition_payment_state(p, "recovery_scheduled") == "recovery_scheduled"
    assert transition_payment_state(p, "recovery_attempted") == "recovery_attempted"
    assert transition_payment_state(p, "recovered") == "recovered"
    # Terminal state rejects subsequent transition
    with pytest.raises(InvalidStateTransitionError):
        transition_payment_state(p, "recovery_attempted")
