"""Payments API."""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import or_
from agents.strategy_engine import recommend_with_explanation
from database.db import get_db
from database.models import Payment, AuditEvent
from services.security import mask_email, mask_phone, resolve_merchant_id

router = APIRouter()


@router.get("")
def list_payments(
    db: Session = Depends(get_db),
    merchant_id: str = Depends(resolve_merchant_id),
    status: str = Query(None),
    recovery_status: str = Query(None),
    search: str = Query(None),
    mask_pii: bool = Query(True),
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
):
    """List payments scoped to the authenticated/active merchant with optional PII masking."""
    query = db.query(Payment).filter(Payment.merchant_id == merchant_id)

    if status:
        query = query.filter(Payment.status == status)
    if recovery_status:
        query = query.filter(Payment.recovery_status == recovery_status)
    if search:
        query = query.filter(
            or_(
                Payment.id.contains(search),
                Payment.customer_name.ilike(f"%{search}%"),
                Payment.customer_id.contains(search),
            )
        )

    total = query.count()
    payments = query.order_by(Payment.created_at.desc()).offset((page - 1) * per_page).limit(per_page).all()

    return {
        "merchant_id": merchant_id,
        "payments": [_payment_to_dict(p, mask_pii=mask_pii) for p in payments],
        "total": total,
        "page": page,
        "per_page": per_page,
        "total_pages": (total + per_page - 1) // per_page,
    }


@router.get("/{payment_id}/explain")
def explain_payment_recovery(
    payment_id: str,
    merchant_id: str = Depends(resolve_merchant_id),
    db: Session = Depends(get_db),
):
    """Return explainable ML recovery probability, log-odds factor attributions, and guardrail decision."""
    payment = db.query(Payment).filter(Payment.id == payment_id, Payment.merchant_id == merchant_id).first()
    if not payment:
        raise HTTPException(status_code=404, detail="Payment not found for merchant.")
    return {
        "payment_id": payment_id,
        "merchant_id": merchant_id,
        "lifecycle_state": payment.lifecycle_state,
        "explanation": recommend_with_explanation(payment),
    }


@router.get("/{payment_id}")
def get_payment(
    payment_id: str,
    mask_pii: bool = Query(True),
    merchant_id: str = Depends(resolve_merchant_id),
    db: Session = Depends(get_db),
):
    """Get payment details scoped to merchant with hash-chained audit trail."""
    payment = db.query(Payment).filter(Payment.id == payment_id, Payment.merchant_id == merchant_id).first()
    if not payment:
        return {"error": "Payment not found"}

    # Get audit events for this payment
    events = db.query(AuditEvent).filter(
        AuditEvent.payment_id == payment_id,
        AuditEvent.merchant_id == merchant_id,
    ).order_by(AuditEvent.timestamp.asc()).all()

    # Get customer's other payments
    customer_payments = db.query(Payment).filter(
        Payment.customer_id == payment.customer_id,
        Payment.merchant_id == merchant_id,
    ).order_by(Payment.created_at.desc()).limit(10).all()

    return {
        "payment": _payment_to_dict(payment, mask_pii=mask_pii),
        "ml_explanation": recommend_with_explanation(payment),
        "audit_trail": [
            {
                "id": e.id,
                "timestamp": e.timestamp.isoformat() if e.timestamp else None,
                "action": e.agent_action,
                "reason": e.reason,
                "tool_called": e.tool_called,
                "result": e.result,
                "amount": e.amount,
                "policy_check": e.policy_check,
                "status": e.status,
                "prev_hash": e.prev_hash,
                "event_hash": e.event_hash,
            }
            for e in events
        ],
        "customer_payments": [_payment_to_dict(p, mask_pii=mask_pii) for p in customer_payments],
    }


def _payment_to_dict(p, mask_pii: bool = True):
    return {
        "id": p.id,
        "merchant_id": p.merchant_id,
        "lifecycle_state": p.lifecycle_state,
        "customer_id": p.customer_id,
        "customer_name": p.customer_name,
        "customer_email": mask_email(p.customer_email) if mask_pii else p.customer_email,
        "customer_phone": mask_phone(p.customer_phone) if mask_pii else p.customer_phone,
        "amount": p.amount,
        "currency": p.currency,
        "payment_method": p.payment_method,
        "status": p.status,
        "failure_code": p.failure_code,
        "failure_reason": p.failure_reason,
        "failure_category": p.failure_category,
        "attempt_count": p.attempt_count,
        "created_at": p.created_at.isoformat() if p.created_at else None,
        "last_attempt_at": p.last_attempt_at.isoformat() if p.last_attempt_at else None,
        "customer_success_rate": p.customer_success_rate,
        "previous_successful_payments": p.previous_successful_payments,
        "previous_failed_payments": p.previous_failed_payments,
        "recovery_status": p.recovery_status,
        "recovery_action": p.recovery_action,
        "recovery_reason": p.recovery_reason,
        "recovery_messages_sent": p.recovery_messages_sent,
        "recovered_amount": p.recovered_amount,
        "recovery_started_at": p.recovery_started_at.isoformat() if p.recovery_started_at else None,
        "recovery_completed_at": p.recovery_completed_at.isoformat() if p.recovery_completed_at else None,
        "ai_diagnosis": p.ai_diagnosis,
        "ai_confidence": p.ai_confidence,
        "ai_recommendation": p.ai_recommendation,
        "requires_human_approval": p.requires_human_approval,
        "escalation_reason": p.escalation_reason,
        "escalation_priority": p.escalation_priority,
        "escalation_status": p.escalation_status,
        "payment_link": p.payment_link,
    }
