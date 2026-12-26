"""Escalation management API."""
from datetime import datetime
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session
from database.db import get_db
from database.models import Payment, AuditEvent

router = APIRouter()


class EscalationAction(BaseModel):
    action: str  # approve, reject, resolve
    notes: str = ""


@router.get("")
def list_escalations(
    db: Session = Depends(get_db),
    status: str = Query(None),
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
):
    """List escalated payments."""
    query = db.query(Payment).filter(Payment.recovery_status == "escalated")
    
    if status:
        query = query.filter(Payment.escalation_status == status)
    
    total = query.count()
    payments = query.order_by(Payment.created_at.desc()).offset((page - 1) * per_page).limit(per_page).all()
    
    return {
        "escalations": [
            {
                "id": p.id,
                "customer_name": p.customer_name,
                "amount": p.amount,
                "payment_method": p.payment_method,
                "failure_category": p.failure_category,
                "escalation_reason": p.escalation_reason,
                "escalation_priority": p.escalation_priority,
                "escalation_status": p.escalation_status,
                "ai_recommendation": p.ai_recommendation,
                "ai_confidence": p.ai_confidence,
                "created_at": p.created_at.isoformat() if p.created_at else None,
                "attempt_count": p.attempt_count,
            }
            for p in payments
        ],
        "total": total,
        "page": page,
    }


@router.post("/{payment_id}/action")
def take_escalation_action(payment_id: str, body: EscalationAction, db: Session = Depends(get_db)):
    """Approve, reject, or resolve an escalated payment."""
    payment = db.query(Payment).filter(Payment.id == payment_id).first()
    if not payment:
        return {"error": "Payment not found"}
    
    if body.action == "approve":
        payment.escalation_status = "approved"
        payment.recovery_status = "in_progress"
        result_text = "approved"
    elif body.action == "reject":
        payment.escalation_status = "rejected"
        payment.recovery_status = "stopped"
        payment.recovery_completed_at = datetime.utcnow()
        result_text = "rejected"
    elif body.action == "resolve":
        payment.escalation_status = "resolved"
        payment.recovery_status = "recovered"
        payment.recovered_amount = payment.amount
        payment.recovery_completed_at = datetime.utcnow()
        payment.escalation_resolved_at = datetime.utcnow()
        result_text = "resolved"
    else:
        return {"error": "Invalid action"}
    
    # Record tamper-evident SHA-256 hash-chained audit event
    from services.audit_chain import append_chained_audit_event
    append_chained_audit_event(
        db=db,
        payment_id=payment_id,
        agent_action=f"HUMAN_{body.action.upper()}",
        reason=body.notes or f"Human {body.action} escalation",
        tool_called="escalation_action",
        result=result_text,
        amount=payment.amount if body.action == "resolve" else 0,
        policy_check="Human review completed",
        status=payment.recovery_status,
        merchant_id=payment.merchant_id or "merch_demo",
    )
    
    return {"success": True, "payment_id": payment_id, "action": body.action, "status": payment.recovery_status}
