"""Razorpay test-mode webhook ingestion API."""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, Header, Request
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from database.db import get_db
from database.models import WebhookEvent
from services.webhook_service import process_webhook

router = APIRouter()


@router.post("/razorpay")
async def receive_razorpay_webhook(
    request: Request,
    x_razorpay_signature: Optional[str] = Header(None),
    x_razorpay_event_id: Optional[str] = Header(None),
    db: Session = Depends(get_db),
):
    """Verify HMAC-SHA256 signature, enforce replay protection, and process idempotently."""
    raw_body = await request.body()
    result = process_webhook(
        db=db,
        raw_body=raw_body,
        signature=x_razorpay_signature or "",
        event_id_header=x_razorpay_event_id,
    )
    if not result["accepted"]:
        return JSONResponse(status_code=result["status_code"], content=result)
    return result


@router.get("/events")
def list_webhook_events(limit: int = 50, db: Session = Depends(get_db)):
    rows = db.query(WebhookEvent).order_by(WebhookEvent.received_at.desc()).limit(limit).all()
    return {
        "events": [
            {
                "idempotency_key": r.idempotency_key,
                "merchant_id": r.merchant_id,
                "event_type": r.event_type,
                "normalized_status": r.normalized_status,
                "payment_id": r.payment_id,
                "signature_valid": r.signature_valid,
                "processing_status": r.processing_status,
                "received_at": r.received_at.isoformat() if r.received_at else None,
            }
            for r in rows
        ]
    }
