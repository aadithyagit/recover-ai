"""Settings and demo mode API."""
from datetime import datetime
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session
from database.db import get_db
from database.models import DemoSettings
from database.seed import reset_database

router = APIRouter()


class SettingsUpdate(BaseModel):
    demo_mode: bool = True
    retry_limit: int = 3
    message_limit: int = 2
    autonomous_amount_limit: float = 10000.0
    retry_success_probability: float = 0.65
    payment_link_success_probability: float = 0.55
    reminder_success_probability: float = 0.35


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
    """Update demo settings."""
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


@router.post("/reset")
def reset_data(db: Session = Depends(get_db)):
    """Reset all data and re-seed."""
    reset_database(db)
    return {"success": True, "message": "Database reset with fresh synthetic data"}
