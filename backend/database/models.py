"""SQLAlchemy models for RecoverAI."""
from datetime import datetime
from sqlalchemy import Column, String, Float, Integer, DateTime, Boolean, Text, JSON
from database.db import Base

class Payment(Base):
    __tablename__ = "payments"

    id = Column(String, primary_key=True, index=True)
    customer_id = Column(String, index=True, nullable=False)
    customer_name = Column(String, nullable=False)
    customer_email = Column(String, nullable=True)
    customer_phone = Column(String, nullable=True)
    amount = Column(Float, nullable=False)
    currency = Column(String, default="INR")
    payment_method = Column(String, nullable=False)  # upi, card, netbanking, wallet
    status = Column(String, nullable=False, index=True)  # success, failed, pending
    failure_code = Column(String, nullable=True)
    failure_reason = Column(String, nullable=True)
    failure_category = Column(String, nullable=True, index=True)
    attempt_count = Column(Integer, default=1)
    max_attempts = Column(Integer, default=3)
    created_at = Column(DateTime, default=datetime.utcnow)
    last_attempt_at = Column(DateTime, nullable=True)
    
    # Customer history fields
    customer_success_rate = Column(Float, default=0.0)
    previous_successful_payments = Column(Integer, default=0)
    previous_failed_payments = Column(Integer, default=0)
    
    # Recovery fields
    recovery_status = Column(String, default="pending")  # pending, in_progress, recovered, failed, escalated, stopped
    recovery_action = Column(String, nullable=True)  # retry, payment_link, reminder, scheduled_retry, escalate, stop
    recovery_reason = Column(String, nullable=True)
    recovery_messages_sent = Column(Integer, default=0)
    recovered_amount = Column(Float, default=0.0)
    recovery_started_at = Column(DateTime, nullable=True)
    recovery_completed_at = Column(DateTime, nullable=True)
    
    # AI fields
    ai_diagnosis = Column(Text, nullable=True)
    ai_confidence = Column(Float, nullable=True)
    ai_recommendation = Column(String, nullable=True)
    requires_human_approval = Column(Boolean, default=False)
    
    # Escalation fields
    escalation_reason = Column(String, nullable=True)
    escalation_priority = Column(String, nullable=True)  # low, medium, high, critical
    escalation_status = Column(String, nullable=True)  # pending, approved, rejected, resolved
    escalation_resolved_at = Column(DateTime, nullable=True)
    
    # Payment link
    payment_link = Column(String, nullable=True)


class AuditEvent(Base):
    __tablename__ = "audit_events"

    id = Column(Integer, primary_key=True, autoincrement=True)
    timestamp = Column(DateTime, default=datetime.utcnow, index=True)
    payment_id = Column(String, index=True, nullable=False)
    agent_action = Column(String, nullable=False)
    reason = Column(Text, nullable=True)
    tool_called = Column(String, nullable=True)
    result = Column(String, nullable=True)  # success, failed, skipped, escalated
    amount = Column(Float, nullable=True)
    policy_check = Column(Text, nullable=True)
    status = Column(String, nullable=True)
    details = Column(JSON, nullable=True)


class DemoSettings(Base):
    __tablename__ = "demo_settings"

    id = Column(Integer, primary_key=True, default=1)
    demo_mode = Column(Boolean, default=True)
    retry_limit = Column(Integer, default=3)
    message_limit = Column(Integer, default=2)
    autonomous_amount_limit = Column(Float, default=10000.0)
    retry_success_probability = Column(Float, default=0.65)
    payment_link_success_probability = Column(Float, default=0.55)
    reminder_success_probability = Column(Float, default=0.35)
    updated_at = Column(DateTime, default=datetime.utcnow)
