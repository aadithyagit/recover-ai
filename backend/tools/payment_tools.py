"""Agent tools for payment data retrieval and recovery execution."""
from datetime import datetime
from sqlalchemy.orm import Session
from database.models import Payment, AuditEvent, DemoSettings
from policies.guardrails import RecoveryGuardrails
from services.simulation import PaymentSimulator


def get_payment_details(db: Session, payment_id: str) -> dict:
    """Retrieve complete payment information."""
    payment = db.query(Payment).filter(Payment.id == payment_id).first()
    if not payment:
        return {"error": f"Payment {payment_id} not found"}
    return {
        "id": payment.id,
        "customer_id": payment.customer_id,
        "customer_name": payment.customer_name,
        "amount": payment.amount,
        "currency": payment.currency,
        "payment_method": payment.payment_method,
        "status": payment.status,
        "failure_code": payment.failure_code,
        "failure_reason": payment.failure_reason,
        "failure_category": payment.failure_category,
        "attempt_count": payment.attempt_count,
        "created_at": str(payment.created_at),
        "last_attempt_at": str(payment.last_attempt_at),
        "recovery_status": payment.recovery_status,
        "recovery_messages_sent": payment.recovery_messages_sent,
        "recovered_amount": payment.recovered_amount,
    }


def get_customer_history(db: Session, customer_id: str) -> dict:
    """Retrieve customer payment history."""
    payments = db.query(Payment).filter(Payment.customer_id == customer_id).all()
    if not payments:
        return {"error": f"Customer {customer_id} not found"}
    
    successful = [p for p in payments if p.status == "success"]
    failed = [p for p in payments if p.status == "failed"]
    total_amount = sum(p.amount for p in payments)
    
    return {
        "customer_id": customer_id,
        "customer_name": payments[0].customer_name,
        "total_payments": len(payments),
        "successful_payments": len(successful),
        "failed_payments": len(failed),
        "success_rate": round(len(successful) / len(payments) * 100, 1) if payments else 0,
        "total_amount": round(total_amount, 2),
        "average_amount": round(total_amount / len(payments), 2) if payments else 0,
        "payment_methods": list(set(p.payment_method for p in payments)),
        "customer_success_rate": payments[0].customer_success_rate,
    }


def classify_failure(payment) -> dict:
    """Deterministic failure classification based on failure category."""
    category = getattr(payment, "failure_category", "unknown") or "unknown"
    
    classification = {
        "bank_timeout": {
            "type": "transient",
            "severity": "medium",
            "recoverable": True,
            "recommended_action": "RETRY_PAYMENT",
            "description": "Transient bank timeout - likely to succeed on retry",
        },
        "insufficient_funds": {
            "type": "customer_side",
            "severity": "medium",
            "recoverable": True,
            "recommended_action": "SEND_REMINDER",
            "description": "Insufficient funds - customer may need time to add funds",
        },
        "technical_error": {
            "type": "transient",
            "severity": "low",
            "recoverable": True,
            "recommended_action": "RETRY_PAYMENT",
            "description": "Technical error in payment pipeline - retry recommended",
        },
        "authentication_failure": {
            "type": "customer_side",
            "severity": "medium",
            "recoverable": True,
            "recommended_action": "GENERATE_PAYMENT_LINK",
            "description": "Authentication incomplete - new payment link recommended",
        },
        "network_error": {
            "type": "transient",
            "severity": "low",
            "recoverable": True,
            "recommended_action": "RETRY_PAYMENT",
            "description": "Network connectivity issue - retry recommended",
        },
        "payment_method_error": {
            "type": "permanent",
            "severity": "high",
            "recoverable": False,
            "recommended_action": "GENERATE_PAYMENT_LINK",
            "description": "Payment method invalid - customer needs to use alternative method",
        },
        "unknown": {
            "type": "unknown",
            "severity": "high",
            "recoverable": False,
            "recommended_action": "ESCALATE",
            "description": "Unknown failure - requires manual investigation",
        },
    }
    
    result = classification.get(category, classification["unknown"])
    result["failure_category"] = category
    result["failure_code"] = getattr(payment, "failure_code", "UNKNOWN")
    result["failure_reason"] = getattr(payment, "failure_reason", "Unknown reason")
    return result


def check_recovery_policy(db: Session, payment_id: str) -> dict:
    """Check all recovery policies for a payment."""
    payment = db.query(Payment).filter(Payment.id == payment_id).first()
    if not payment:
        return {"error": "Payment not found", "allowed": False}
    
    settings = db.query(DemoSettings).first()
    guardrails = RecoveryGuardrails(
        retry_limit=settings.retry_limit if settings else 3,
        message_limit=settings.message_limit if settings else 2,
        autonomous_amount_limit=settings.autonomous_amount_limit if settings else 10000.0,
    )
    
    result = guardrails.check_all_policies(payment)
    return {
        "allowed": result.allowed,
        "reason": result.reason,
        "policy_name": result.policy_name,
        "details": result.details,
        "payment_id": payment_id,
        "amount": payment.amount,
        "attempt_count": payment.attempt_count,
        "messages_sent": payment.recovery_messages_sent,
    }


def retry_payment(db: Session, payment_id: str) -> dict:
    """Execute a payment retry (simulated in demo mode)."""
    payment = db.query(Payment).filter(Payment.id == payment_id).first()
    if not payment:
        return {"error": "Payment not found", "success": False}
    
    settings = db.query(DemoSettings).first()
    guardrails = RecoveryGuardrails(
        retry_limit=settings.retry_limit if settings else 3,
        message_limit=settings.message_limit if settings else 2,
        autonomous_amount_limit=settings.autonomous_amount_limit if settings else 10000.0,
    )
    
    # Enforce guardrails
    policy = guardrails.can_retry(payment)
    if not policy.allowed:
        return {"error": policy.reason, "success": False, "policy_blocked": True}
    
    # Simulate retry
    simulator = PaymentSimulator(
        retry_success_prob=settings.retry_success_probability if settings else 0.65,
    )
    result = simulator.simulate_retry(payment)
    
    # Update payment
    payment.attempt_count += 1
    payment.last_attempt_at = datetime.utcnow()
    if result["success"]:
        payment.status = "success"
        payment.recovery_status = "recovered"
        payment.recovery_action = "retry"
        payment.recovered_amount = payment.amount
        payment.recovery_completed_at = datetime.utcnow()
    else:
        payment.recovery_status = "failed"
    
    # Record audit
    audit = AuditEvent(
        payment_id=payment_id,
        agent_action="RETRY_PAYMENT",
        reason=f"Retry attempt {payment.attempt_count} for {payment.failure_category} failure",
        tool_called="retry_payment",
        result="success" if result["success"] else "failed",
        amount=payment.amount if result["success"] else 0,
        policy_check=f"Retry {payment.attempt_count}/{guardrails.retry_limit}, Amount ₹{payment.amount:,.2f}",
        status=payment.recovery_status,
    )
    db.add(audit)
    db.commit()
    
    result["payment_id"] = payment_id
    result["attempt_count"] = payment.attempt_count
    return result


def generate_payment_link(db: Session, payment_id: str) -> dict:
    """Generate a payment link for customer recovery."""
    payment = db.query(Payment).filter(Payment.id == payment_id).first()
    if not payment:
        return {"error": "Payment not found", "success": False}
    
    settings = db.query(DemoSettings).first()
    guardrails = RecoveryGuardrails(
        autonomous_amount_limit=settings.autonomous_amount_limit if settings else 10000.0,
    )
    
    # Check high value
    hv = guardrails.check_high_value(payment)
    if not hv.allowed:
        return {"error": hv.reason, "success": False, "policy_blocked": True}
    
    # Check already recovered
    ar = guardrails.check_already_recovered(payment)
    if not ar.allowed:
        return {"error": ar.reason, "success": False, "policy_blocked": True}
    
    simulator = PaymentSimulator(
        payment_link_success_prob=settings.payment_link_success_probability if settings else 0.55,
    )
    result = simulator.simulate_payment_link(payment)
    
    payment.payment_link = result.get("payment_link")
    payment.recovery_action = "payment_link"
    if result["success"]:
        payment.status = "success"
        payment.recovery_status = "recovered"
        payment.recovered_amount = payment.amount
        payment.recovery_completed_at = datetime.utcnow()
    else:
        payment.recovery_status = "in_progress"
    
    audit = AuditEvent(
        payment_id=payment_id,
        agent_action="GENERATE_PAYMENT_LINK",
        reason=f"Payment link generated for {payment.failure_category} failure",
        tool_called="generate_payment_link",
        result="success" if result["success"] else "pending",
        amount=payment.amount if result["success"] else 0,
        policy_check=f"Amount ₹{payment.amount:,.2f} within threshold",
        status=payment.recovery_status,
    )
    db.add(audit)
    db.commit()
    
    result["payment_id"] = payment_id
    return result


def send_recovery_message(db: Session, payment_id: str, channel: str = "email") -> dict:
    """Send a recovery message to the customer."""
    payment = db.query(Payment).filter(Payment.id == payment_id).first()
    if not payment:
        return {"error": "Payment not found", "success": False}
    
    settings = db.query(DemoSettings).first()
    guardrails = RecoveryGuardrails(
        message_limit=settings.message_limit if settings else 2,
    )
    
    policy = guardrails.can_send_message(payment)
    if not policy.allowed:
        return {"error": policy.reason, "success": False, "policy_blocked": True}
    
    simulator = PaymentSimulator(
        reminder_success_prob=settings.reminder_success_probability if settings else 0.35,
    )
    result = simulator.simulate_reminder(payment, channel)
    
    payment.recovery_messages_sent += 1
    payment.recovery_action = "reminder"
    if result["success"]:
        payment.status = "success"
        payment.recovery_status = "recovered"
        payment.recovered_amount = payment.amount
        payment.recovery_completed_at = datetime.utcnow()
    else:
        payment.recovery_status = "in_progress"
    
    audit = AuditEvent(
        payment_id=payment_id,
        agent_action="SEND_RECOVERY_MESSAGE",
        reason=f"Recovery {channel} sent for {payment.failure_category} failure",
        tool_called="send_recovery_message",
        result="success" if result["success"] else "sent",
        amount=payment.amount if result["success"] else 0,
        policy_check=f"Messages {payment.recovery_messages_sent}/{guardrails.message_limit}",
        status=payment.recovery_status,
    )
    db.add(audit)
    db.commit()
    
    result["payment_id"] = payment_id
    return result


def schedule_retry(db: Session, payment_id: str) -> dict:
    """Schedule a retry for later."""
    payment = db.query(Payment).filter(Payment.id == payment_id).first()
    if not payment:
        return {"error": "Payment not found", "success": False}
    
    simulator = PaymentSimulator()
    result = simulator.simulate_scheduled_retry(payment)
    
    payment.recovery_status = "in_progress"
    payment.recovery_action = "scheduled_retry"
    
    audit = AuditEvent(
        payment_id=payment_id,
        agent_action="SCHEDULE_RETRY",
        reason=f"Retry scheduled for {payment.failure_category} failure",
        tool_called="schedule_retry",
        result="scheduled",
        amount=0,
        policy_check="Scheduled for later execution",
        status="in_progress",
    )
    db.add(audit)
    db.commit()
    
    result["payment_id"] = payment_id
    return result


def escalate_case(db: Session, payment_id: str, reason: str = "") -> dict:
    """Escalate payment to human review."""
    payment = db.query(Payment).filter(Payment.id == payment_id).first()
    if not payment:
        return {"error": "Payment not found", "success": False}
    
    payment.recovery_status = "escalated"
    payment.recovery_action = "escalate"
    payment.escalation_reason = reason or "Requires human review"
    payment.requires_human_approval = True
    payment.escalation_status = "pending"
    
    # Set priority
    if payment.amount > 10000:
        payment.escalation_priority = "critical"
    elif payment.amount > 5000:
        payment.escalation_priority = "high"
    elif payment.attempt_count >= 3:
        payment.escalation_priority = "high"
    else:
        payment.escalation_priority = "medium"
    
    audit = AuditEvent(
        payment_id=payment_id,
        agent_action="ESCALATE_CASE",
        reason=reason,
        tool_called="escalate_case",
        result="escalated",
        amount=payment.amount,
        policy_check=f"Priority: {payment.escalation_priority}",
        status="escalated",
    )
    db.add(audit)
    db.commit()
    
    return {
        "success": True,
        "payment_id": payment_id,
        "escalation_reason": reason,
        "priority": payment.escalation_priority,
        "status": "escalated",
    }


def stop_recovery(db: Session, payment_id: str, reason: str = "") -> dict:
    """Stop recovery for this payment."""
    payment = db.query(Payment).filter(Payment.id == payment_id).first()
    if not payment:
        return {"error": "Payment not found", "success": False}
    
    payment.recovery_status = "stopped"
    payment.recovery_action = "stop"
    payment.recovery_reason = reason or "Recovery stopped by policy"
    payment.recovery_completed_at = datetime.utcnow()
    
    audit = AuditEvent(
        payment_id=payment_id,
        agent_action="STOP_RECOVERY",
        reason=reason,
        tool_called="stop_recovery",
        result="stopped",
        amount=0,
        policy_check="Recovery terminated",
        status="stopped",
    )
    db.add(audit)
    db.commit()
    
    return {
        "success": True,
        "payment_id": payment_id,
        "reason": reason,
        "status": "stopped",
    }


def record_audit_event(db: Session, payment_id: str, action: str, reason: str = "",
                        tool: str = "", result: str = "", amount: float = 0,
                        policy: str = "", status: str = "", merchant_id: str = "merch_demo") -> dict:
    """Record a tamper-evident SHA-256 hash-chained audit event."""
    from services.audit_chain import append_chained_audit_event
    audit = append_chained_audit_event(
        db=db,
        payment_id=payment_id,
        agent_action=action,
        reason=reason,
        tool_called=tool,
        result=result,
        amount=amount,
        policy_check=policy,
        status=status,
        merchant_id=merchant_id,
        commit=True,
    )
    return {"success": True, "audit_id": audit.id, "event_hash": audit.event_hash, "prev_hash": audit.prev_hash}
