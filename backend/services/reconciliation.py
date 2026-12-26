"""Financial reconciliation comparing synthetic gateway events against the internal payment ledger."""

from __future__ import annotations

import csv
import io
from collections import Counter
from datetime import datetime
from typing import List

from sqlalchemy.orm import Session

from database.models import GatewayEvent, Payment


def seed_synthetic_gateway_events(db: Session, merchant_id: str = "merch_demo") -> int:
    """Populate realistic gateway settlement events including intentional discrepancies for demos."""
    existing = db.query(GatewayEvent).filter(GatewayEvent.merchant_id == merchant_id).count()
    if existing > 0:
        return 0

    payments = (
        db.query(Payment)
        .filter(Payment.merchant_id == merchant_id)
        .order_by(Payment.created_at.desc())
        .limit(40)
        .all()
    )
    created = 0
    for idx, p in enumerate(payments):
        status = "success" if p.status == "success" or p.recovery_status == "recovered" else "failed"
        amount = p.amount

        # Inject controlled synthetic reconciliation anomalies (never real funds)
        if idx == 0:
            continue  # Missing in gateway
        if idx == 1:
            amount = round(p.amount + 25.0, 2)  # Amount mismatch
        if idx == 2:
            status = "success" if status == "failed" else "failed"  # Status mismatch
        if idx == 3:
            # Duplicate gateway event
            db.add(GatewayEvent(gateway_ref=f"gw_dup_{idx}", merchant_id=merchant_id, payment_id=p.id, amount=amount, status=status))
            created += 1

        db.add(GatewayEvent(gateway_ref=f"gw_{idx:04d}", merchant_id=merchant_id, payment_id=p.id, amount=amount, status=status))
        created += 1

    # Orphan transaction present in gateway but missing in internal ledger
    db.add(GatewayEvent(gateway_ref="gw_orphan_001", merchant_id=merchant_id, payment_id="pay_orphan_missing_001", amount=999.0, status="success"))
    created += 1
    db.commit()
    return created


def reconcile_ledger(db: Session, merchant_id: str = "merch_demo") -> dict:
    """Reconcile internal Payment records against GatewayEvent records."""
    payments = db.query(Payment).filter(Payment.merchant_id == merchant_id).all()
    gw_events = db.query(GatewayEvent).filter(GatewayEvent.merchant_id == merchant_id).all()

    internal_map = {p.id: p for p in payments}
    gw_by_pid = {}
    gw_counts = Counter(e.payment_id for e in gw_events)
    for ev in gw_events:
        gw_by_pid.setdefault(ev.payment_id, []).append(ev)

    discrepancies: List[dict] = []

    # 1. Duplicate records in gateway
    for pid, cnt in gw_counts.items():
        if cnt > 1:
            discrepancies.append({
                "type": "duplicate_gateway_record",
                "payment_id": pid,
                "detail": f"{cnt} gateway records found for the same payment_id.",
                "severity": "high",
            })

    # 2. Missing internal record (exists in gateway only)
    for pid, evs in gw_by_pid.items():
        if pid not in internal_map:
            discrepancies.append({
                "type": "missing_internal_record",
                "payment_id": pid,
                "detail": f"Gateway reports {evs[0].status} for ₹{evs[0].amount:.2f} but internal ledger has no record.",
                "severity": "critical",
            })

    # 3. Compare matching records for missing gateway / amount / status mismatch / unresolved attempts
    for pid, p in internal_map.items():
        expected_status = "success" if (p.status == "success" or p.recovery_status == "recovered") else "failed"
        if pid not in gw_by_pid:
            # Only flag if gateway dataset covers this cohort
            if gw_events:
                discrepancies.append({
                    "type": "missing_gateway_record",
                    "payment_id": pid,
                    "detail": f"Internal record exists (₹{p.amount:.2f}, {expected_status}) with no matching gateway settlement event.",
                    "severity": "medium",
                })
        else:
            gw = gw_by_pid[pid][0]
            if round(float(gw.amount), 2) != round(float(p.amount), 2):
                discrepancies.append({
                    "type": "amount_mismatch",
                    "payment_id": pid,
                    "detail": f"Internal ₹{p.amount:.2f} vs Gateway ₹{gw.amount:.2f}.",
                    "severity": "critical",
                })
            if gw.status != expected_status:
                discrepancies.append({
                    "type": "status_mismatch",
                    "payment_id": pid,
                    "detail": f"Internal '{expected_status}' vs Gateway '{gw.status}'.",
                    "severity": "high",
                })

        if p.status == "failed" and p.recovery_status in {"in_progress", "scheduled", "recovery_attempted"}:
            discrepancies.append({
                "type": "unresolved_recovery_attempt",
                "payment_id": pid,
                "detail": f"Recovery attempt remains unresolved in state '{p.recovery_status}'.",
                "severity": "medium",
            })

    counts = dict(Counter(d["type"] for d in discrepancies))
    return {
        "merchant_id": merchant_id,
        "reconciled_at": datetime.utcnow().isoformat(),
        "internal_records": len(payments),
        "gateway_records": len(gw_events),
        "total_discrepancies": len(discrepancies),
        "counts_by_type": counts,
        "discrepancies": discrepancies,
        "simulation_notice": "Reconciliation runs against synthetic gateway settlement events (no real funds).",
    }


def export_reconciliation_csv(report: dict) -> str:
    """Export reconciliation discrepancies as CSV text."""
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=["type", "severity", "payment_id", "detail"])
    writer.writeheader()
    for row in report.get("discrepancies", []):
        writer.writerow(row)
    return buf.getvalue()
