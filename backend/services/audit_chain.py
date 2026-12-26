"""Tamper-evident SHA-256 hash-chained audit logging and chain verification."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime
from typing import Optional

from sqlalchemy.orm import Session

from database.models import AuditEvent

GENESIS_HASH = "0" * 64


def compute_event_hash(
    prev_hash: str,
    timestamp_iso: str,
    merchant_id: str,
    payment_id: str,
    agent_action: str,
    tool_called: Optional[str],
    result: Optional[str],
    amount: Optional[float],
    policy_check: Optional[str],
    status: Optional[str],
    reason: Optional[str],
) -> str:
    """Compute canonical SHA-256 digest linking this audit event to the previous hash."""
    payload = {
        "prev_hash": prev_hash,
        "timestamp": timestamp_iso,
        "merchant_id": merchant_id,
        "payment_id": payment_id,
        "agent_action": agent_action,
        "tool_called": tool_called or "",
        "result": result or "",
        "amount": round(float(amount or 0.0), 2),
        "policy_check": policy_check or "",
        "status": status or "",
        "reason": reason or "",
    }
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def append_chained_audit_event(
    db: Session,
    payment_id: str,
    agent_action: str,
    reason: str = "",
    tool_called: str = "",
    result: str = "",
    amount: float = 0.0,
    policy_check: str = "",
    status: str = "",
    details: Optional[dict] = None,
    merchant_id: str = "merch_demo",
    commit: bool = True,
) -> AuditEvent:
    """Append a new AuditEvent cryptographically chained to the latest hash."""
    latest = (
        db.query(AuditEvent)
        .filter(AuditEvent.event_hash.isnot(None))
        .order_by(AuditEvent.id.desc())
        .first()
    )
    prev_hash = latest.event_hash if latest and latest.event_hash else GENESIS_HASH
    ts = datetime.utcnow().replace(microsecond=0)
    digest = compute_event_hash(
        prev_hash=prev_hash,
        timestamp_iso=ts.isoformat(),
        merchant_id=merchant_id,
        payment_id=payment_id,
        agent_action=agent_action,
        tool_called=tool_called,
        result=result,
        amount=amount,
        policy_check=policy_check,
        status=status,
        reason=reason,
    )
    event = AuditEvent(
        timestamp=ts,
        merchant_id=merchant_id,
        payment_id=payment_id,
        agent_action=agent_action,
        reason=reason,
        tool_called=tool_called,
        result=result,
        amount=round(float(amount or 0.0), 2),
        policy_check=policy_check,
        status=status,
        details=details,
        prev_hash=prev_hash,
        event_hash=digest,
    )
    db.add(event)
    if commit:
        db.commit()
        db.refresh(event)
    else:
        db.flush()
    return event


def verify_audit_chain(db: Session) -> dict:
    """Verify every hash-chained audit record from genesis onward and report tampering."""
    events = (
        db.query(AuditEvent)
        .filter(AuditEvent.event_hash.isnot(None))
        .order_by(AuditEvent.id.asc())
        .all()
    )
    expected_prev = GENESIS_HASH
    for idx, ev in enumerate(events):
        if ev.prev_hash != expected_prev:
            return {
                "valid": False,
                "checked_events": idx + 1,
                "total_chained_events": len(events),
                "broken_at_id": ev.id,
                "reason": "prev_hash mismatch — record inserted, removed, or reordered.",
            }
        recomputed = compute_event_hash(
            prev_hash=ev.prev_hash,
            timestamp_iso=ev.timestamp.replace(microsecond=0).isoformat() if ev.timestamp else "",
            merchant_id=ev.merchant_id or "merch_demo",
            payment_id=ev.payment_id,
            agent_action=ev.agent_action,
            tool_called=ev.tool_called,
            result=ev.result,
            amount=ev.amount,
            policy_check=ev.policy_check,
            status=ev.status,
            reason=ev.reason,
        )
        if ev.event_hash != recomputed:
            return {
                "valid": False,
                "checked_events": idx + 1,
                "total_chained_events": len(events),
                "broken_at_id": ev.id,
                "reason": "event_hash mismatch — event payload was modified after creation.",
            }
        expected_prev = ev.event_hash

    return {
        "valid": True,
        "checked_events": len(events),
        "total_chained_events": len(events),
        "head_hash": expected_prev if events else GENESIS_HASH,
        "reason": "All hash-chained audit records verified intact.",
    }
