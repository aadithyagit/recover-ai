"""Settings and validated merchant recovery-policy configuration API."""

from datetime import datetime
from typing import List

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from agents.strategy_engine import SUPPORTED_ACTIONS
from database.db import get_db
from database.models import DemoSettings, MerchantPolicy
from database.seed import reset_database
from services.security import resolve_merchant_id

router = APIRouter()


class SettingsUpdate(BaseModel):
    demo_mode: bool = True
    retry_limit: int = Field(3, ge=1, le=5)
    message_limit: int = Field(2, ge=0, le=5)
    autonomous_amount_limit: float = Field(10000.0, gt=0.0, le=100000.0)
    retry_success_probability: float = Field(0.65, ge=0.0, le=1.0)
    payment_link_success_probability: float = Field(0.55, ge=0.0, le=1.0)
    reminder_success_probability: float = Field(0.35, ge=0.0, le=1.0)


class MerchantPolicyUpdate(BaseModel):
    merchant_name: str = Field("Demo Merchant", min_length=2, max_length=128)
    retry_limit: int = Field(3, ge=1, le=5)
    message_limit: int = Field(2, ge=0, le=5)
    autonomous_amount_limit: float = Field(10000.0, gt=0.0, le=100000.0)
    recovery_window_hours: int = Field(72, ge=1, le=168)
    allowed_actions: List[str] = Field(default_factory=lambda: sorted(SUPPORTED_ACTIONS))


@router.get("")
def get_settings(db: Session = Depends(get_db)):
    """Get current demo settings."""
    settings = db.query(DemoSettings).first()
    if not settings:
        settings = DemoSettings(id=1)
        db.add(settings)
        db.commit()

    return {
        "demo_mode": settings.demo_mode,
        "retry_limit": settings.retry_limit,
        "message_limit": settings.message_limit,
        "autonomous_amount_limit": settings.autonomous_amount_limit,
        "retry_success_probability": settings.retry_success_probability,
        "payment_link_success_probability": settings.payment_link_success_probability,
        "reminder_success_probability": settings.reminder_success_probability,
    }


@router.put("")
def update_settings(body: SettingsUpdate, db: Session = Depends(get_db)):
    """Update demo settings with strict safety bounds."""
    settings = db.query(DemoSettings).first()
    if not settings:
        settings = DemoSettings(id=1)
        db.add(settings)

    settings.demo_mode = body.demo_mode
    settings.retry_limit = body.retry_limit
    settings.message_limit = body.message_limit
    settings.autonomous_amount_limit = body.autonomous_amount_limit
    settings.retry_success_probability = body.retry_success_probability
    settings.payment_link_success_probability = body.payment_link_success_probability
    settings.reminder_success_probability = body.reminder_success_probability
    settings.updated_at = datetime.utcnow()
    db.commit()

    return {"success": True, "message": "Settings updated"}


@router.get("/policy")
def get_merchant_policy(
    merchant_id: str = Depends(resolve_merchant_id),
    db: Session = Depends(get_db),
):
    policy = db.query(MerchantPolicy).filter(MerchantPolicy.merchant_id == merchant_id).first()
    if not policy:
        policy = MerchantPolicy(merchant_id=merchant_id, merchant_name=merchant_id)
        db.add(policy)
        db.commit()
        db.refresh(policy)
    return {
        "merchant_id": policy.merchant_id,
        "merchant_name": policy.merchant_name,
        "retry_limit": policy.retry_limit,
        "message_limit": policy.message_limit,
        "autonomous_amount_limit": policy.autonomous_amount_limit,
        "recovery_window_hours": policy.recovery_window_hours,
        "allowed_actions": policy.allowed_actions,
        "escalation_rules": policy.escalation_rules,
    }


@router.put("/policy")
def update_merchant_policy(
    body: MerchantPolicyUpdate,
    merchant_id: str = Depends(resolve_merchant_id),
    db: Session = Depends(get_db),
):
    unknown = set(body.allowed_actions) - SUPPORTED_ACTIONS
    if unknown:
        raise HTTPException(status_code=400, detail=f"Unsupported recovery actions: {sorted(unknown)}")
    if "ESCALATE" not in body.allowed_actions or "STOP" not in body.allowed_actions:
        raise HTTPException(status_code=400, detail="Unsafe policy rejected: ESCALATE and STOP must always remain enabled.")

    policy = db.query(MerchantPolicy).filter(MerchantPolicy.merchant_id == merchant_id).first()
    if not policy:
        policy = MerchantPolicy(merchant_id=merchant_id)
        db.add(policy)
    policy.merchant_name = body.merchant_name
    policy.retry_limit = body.retry_limit
    policy.message_limit = body.message_limit
    policy.autonomous_amount_limit = body.autonomous_amount_limit
    policy.recovery_window_hours = body.recovery_window_hours
    policy.allowed_actions = body.allowed_actions
    policy.updated_at = datetime.utcnow()
    db.commit()
    return {"success": True, "merchant_id": merchant_id, "message": "Merchant policy validated and saved."}


@router.post("/reset")
def reset_data(db: Session = Depends(get_db)):
    """Reset all data and re-seed."""
    reset_database(db)
    return {"success": True, "message": "Database reset with fresh synthetic data"}
