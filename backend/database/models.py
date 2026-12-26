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

    # Multi-merchant isolation & lifecycle state machine
    merchant_id = Column(String, index=True, nullable=False, default="merch_demo")
    lifecycle_state = Column(String, index=True, nullable=False, default="failed")


class AuditEvent(Base):
    __tablename__ = "audit_events"

    id = Column(Integer, primary_key=True, autoincrement=True)
    timestamp = Column(DateTime, default=datetime.utcnow, index=True)
    merchant_id = Column(String, index=True, nullable=False, default="merch_demo")
    payment_id = Column(String, index=True, nullable=False)
    agent_action = Column(String, nullable=False)
    reason = Column(Text, nullable=True)
    tool_called = Column(String, nullable=True)
    result = Column(String, nullable=True)  # success, failed, skipped, escalated
    amount = Column(Float, nullable=True)
    policy_check = Column(Text, nullable=True)
    status = Column(String, nullable=True)
    details = Column(JSON, nullable=True)
    # Tamper-evident SHA-256 hash chain fields
    prev_hash = Column(String(64), nullable=True)
    event_hash = Column(String(64), nullable=True, index=True)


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


class WebhookEvent(Base):
    """Persistent webhook log providing idempotency deduplication and replay auditing."""

    __tablename__ = "webhook_events"

    id = Column(Integer, primary_key=True, autoincrement=True)
    idempotency_key = Column(String(128), unique=True, nullable=False, index=True)
    merchant_id = Column(String(64), nullable=False, index=True, default="merch_demo")
    event_type = Column(String(64), nullable=False)
    normalized_status = Column(String(32), nullable=False)
    payment_id = Column(String(64), nullable=True, index=True)
    signature_valid = Column(Boolean, nullable=False, default=False)
    payload_sha256 = Column(String(64), nullable=False)
    event_timestamp = Column(Integer, nullable=True)
    processing_status = Column(String(32), nullable=False, default="processed")
    raw_summary = Column(JSON, nullable=True)
    received_at = Column(DateTime, default=datetime.utcnow, index=True)


class MerchantPolicy(Base):
    """Per-merchant policy configuration bounded by hard safety invariants."""

    __tablename__ = "merchant_policies"

    merchant_id = Column(String(64), primary_key=True)
    merchant_name = Column(String(128), nullable=False, default="Demo Merchant")
    api_key_hash = Column(String(128), nullable=True)
    retry_limit = Column(Integer, nullable=False, default=3)
    message_limit = Column(Integer, nullable=False, default=2)
    autonomous_amount_limit = Column(Float, nullable=False, default=10000.0)
    recovery_window_hours = Column(Integer, nullable=False, default=72)
    allowed_actions = Column(JSON, nullable=False, default=lambda: [
        "RETRY_PAYMENT", "SCHEDULE_RETRY", "GENERATE_PAYMENT_LINK", "SEND_REMINDER", "ESCALATE", "STOP"
    ])
    escalation_rules = Column(JSON, nullable=False, default=lambda: {
        "escalate_high_value": True,
        "escalate_invalid_data": True,
        "escalate_unknown_failure": True,
    })
    updated_at = Column(DateTime, default=datetime.utcnow)


class RecoveryJob(Base):
    """Queue item for async payment recovery with bounded retries, backoff, and DLQ."""

    __tablename__ = "recovery_jobs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    job_id = Column(String(64), unique=True, nullable=False, index=True)
    idempotency_key = Column(String(128), unique=True, nullable=False, index=True)
    merchant_id = Column(String(64), nullable=False, index=True, default="merch_demo")
    payment_id = Column(String(64), nullable=False, index=True)
    status = Column(String(32), nullable=False, default="queued", index=True)  # queued|processing|completed|retry_wait|dead_letter
    attempts = Column(Integer, nullable=False, default=0)
    max_attempts = Column(Integer, nullable=False, default=3)
    next_run_at = Column(DateTime, default=datetime.utcnow, index=True)
    last_error = Column(Text, nullable=True)
    result_summary = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow)


class ToolExecutionLock(Base):
    """Idempotency ledger preventing duplicate execution of agent tools for the same action key."""

    __tablename__ = "tool_execution_locks"

    execution_key = Column(String(160), primary_key=True)
    payment_id = Column(String(64), nullable=False, index=True)
    tool_name = Column(String(64), nullable=False)
    outcome = Column(JSON, nullable=True)
    executed_at = Column(DateTime, default=datetime.utcnow)


class GatewayEvent(Base):
    """Synthetic gateway settlement events used by the SQL/data financial reconciliation module."""

    __tablename__ = "gateway_events"

    id = Column(Integer, primary_key=True, autoincrement=True)
    gateway_ref = Column(String(64), nullable=False, index=True)
    merchant_id = Column(String(64), nullable=False, index=True, default="merch_demo")
    payment_id = Column(String(64), nullable=False, index=True)
    amount = Column(Float, nullable=False)
    status = Column(String(32), nullable=False)  # success | failed | refunded
    occurred_at = Column(DateTime, default=datetime.utcnow)
