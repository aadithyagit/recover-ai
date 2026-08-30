"""Audit trail API."""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from database.db import get_db
from database.models import AuditEvent

router = APIRouter()


@router.get("")
def list_audit_events(
    db: Session = Depends(get_db),
    payment_id: str = Query(None),
    action: str = Query(None),
    page: int = Query(1, ge=1),
    per_page: int = Query(50, ge=1, le=200),
):
    """List audit events with optional filters."""
    query = db.query(AuditEvent)
    
    if payment_id:
        query = query.filter(AuditEvent.payment_id == payment_id)
    if action:
        query = query.filter(AuditEvent.agent_action == action)
    
    total = query.count()
    events = query.order_by(AuditEvent.timestamp.desc()).offset((page - 1) * per_page).limit(per_page).all()
    
    return {
        "events": [
            {
                "id": e.id,
                "timestamp": e.timestamp.isoformat() if e.timestamp else None,
                "payment_id": e.payment_id,
                "agent_action": e.agent_action,
                "reason": e.reason,
                "tool_called": e.tool_called,
                "result": e.result,
                "amount": e.amount,
                "policy_check": e.policy_check,
                "status": e.status,
            }
            for e in events
        ],
        "total": total,
        "page": page,
        "per_page": per_page,
    }
