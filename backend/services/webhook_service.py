"""Razorpay test-mode webhook verification, normalization, idempotency, and replay protection."""

from __future__ import annotations

import hashlib
import json
import time
from datetime import datetime
from typing import Optional

from sqlalchemy.orm import Session

from database.models import Payment, WebhookEvent
from services.audit_chain import append_chained_audit_event
from services.security import verify_hmac_signature
from services.state_machine import InvalidStateTransitionError, transition_payment_state

REPLAY_WINDOW_SECONDS = 300  # Reject timestamps older than 5 minutes

EVENT_STATUS_MAP = {
    "payment.failed": "failed",
    "payment.captured": "success",
    "payment.authorized": "pending",
    "refund.processed": "refunded",
}


def normalize_razorpay_event(payload: dict) -> dict:
    """Normalize Razorpay webhook JSON into a uniform internal recovery event."""
    event_type = str(payload.get("event", "unknown")).strip().lower()
    entity = (
        payload.get("payload", {})
        .get("payment", {})
        .get("entity", {})
    )
    amount_paise = entity.get("amount")
    amount_inr = round(float(amount_paise) / 100.0, 2) if amount_paise is not None else float(entity.get("amount_inr", 0.0) or 0.0)
    return {
        "event_type": event_type,
        "normalized_status": EVENT_STATUS_MAP.get(event_type, "unknown"),
        "payment_id": entity.get("id") or payload.get("payment_id"),
        "amount": amount_inr,
        "currency": entity.get("currency", "INR"),
        "payment_method": entity.get("method", "unknown"),
        "failure_code": entity.get("error_code"),
        "failure_reason": entity.get("error_description"),
        "event_timestamp": int(payload.get("created_at") or entity.get("created_at") or 0),
        "merchant_id": str(payload.get("account_id") or entity.get("notes", {}).get("merchant_id") or "merch_demo"),
    }


def process_webhook(
    db: Session,
    raw_body: bytes,
    signature: str,
    event_id_header: Optional[str] = None,
    secret: Optional[str] = None,
    enforce_replay_window: bool = True,
    now_epoch: Optional[int] = None,
) -> dict:
    """Validate HMAC signature, enforce replay protection, deduplicate idempotently, and update state."""
    if not verify_hmac_signature(raw_body, signature, secret=secret):
        return {
            "accepted": False,
            "status_code": 401,
            "reason": "Invalid HMAC-SHA256 webhook signature.",
        }

    try:
        payload = json.loads(raw_body.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return {"accepted": False, "status_code": 400, "reason": "Malformed JSON payload."}

    norm = normalize_razorpay_event(payload)
    now_ts = int(now_epoch if now_epoch is not None else time.time())
    if enforce_replay_window and norm["event_timestamp"] > 0:
        if abs(now_ts - norm["event_timestamp"]) > REPLAY_WINDOW_SECONDS:
            return {
                "accepted": False,
                "status_code": 409,
                "reason": f"Webhook timestamp outside {REPLAY_WINDOW_SECONDS}s replay protection window.",
            }

    payload_sha = hashlib.sha256(raw_body).hexdigest()
    idempotency_key = (
        event_id_header.strip()
        if event_id_header and event_id_header.strip()
        else f"rzp:{payload_sha}"
    )

    existing = db.query(WebhookEvent).filter(WebhookEvent.idempotency_key == idempotency_key).first()
    if existing:
        return {
            "accepted": True,
            "duplicate": True,
            "status_code": 200,
            "idempotency_key": idempotency_key,
            "event_type": existing.event_type,
            "payment_id": existing.payment_id,
            "processing_status": "deduplicated",
        }

    proc_status = "processed"
    payment_id = norm["payment_id"]
    if payment_id:
        payment = db.query(Payment).filter(Payment.id == payment_id).first()
        if payment:
            # Guard out-of-order stale failures arriving after payment already succeeded/recovered
            if norm["normalized_status"] == "failed" and (
                payment.status == "success" or payment.recovery_status == "recovered"
            ):
                proc_status = "ignored_out_of_order"
            elif norm["normalized_status"] == "success":
                payment.status = "success"
                payment.recovery_status = "recovered"
                payment.recovered_amount = payment.amount
                payment.recovery_completed_at = datetime.utcnow()
                try:
                    transition_payment_state(payment, "recovered")
                except InvalidStateTransitionError:
                    payment.lifecycle_state = "recovered"
                proc_status = "recovered_by_webhook"
            elif norm["normalized_status"] == "failed":
                payment.status = "failed"
                payment.failure_code = norm["failure_code"] or payment.failure_code
                payment.failure_reason = norm["failure_reason"] or payment.failure_reason
                proc_status = "marked_failed"
            append_chained_audit_event(
                db=db,
                payment_id=payment_id,
                agent_action=f"WEBHOOK_{norm['event_type'].upper().replace('.', '_')}",
                reason=f"Normalized status={norm['normalized_status']} ({proc_status})",
                tool_called="webhook_processor",
                result=proc_status,
                amount=norm["amount"] or payment.amount,
                policy_check="HMAC verified + idempotent + replay-checked",
                status=proc_status,
                merchant_id=payment.merchant_id or norm["merchant_id"],
                commit=False,
            )

    record = WebhookEvent(
        idempotency_key=idempotency_key,
        merchant_id=norm["merchant_id"],
        event_type=norm["event_type"],
        normalized_status=norm["normalized_status"],
        payment_id=payment_id,
        signature_valid=True,
        payload_sha256=payload_sha,
        event_timestamp=norm["event_timestamp"] or None,
        processing_status=proc_status,
        raw_summary=norm,
    )
    db.add(record)
    db.commit()

    return {
        "accepted": True,
        "duplicate": False,
        "status_code": 200,
        "idempotency_key": idempotency_key,
        "event_type": norm["event_type"],
        "normalized_status": norm["normalized_status"],
        "payment_id": payment_id,
        "processing_status": proc_status,
    }
