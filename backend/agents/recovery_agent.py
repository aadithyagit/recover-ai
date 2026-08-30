"""Main Recovery Agent - orchestrates the recovery workflow for each payment."""
from datetime import datetime
from sqlalchemy.orm import Session
from database.models import Payment, DemoSettings, AuditEvent
from tools.payment_tools import (
    get_payment_details, get_customer_history, classify_failure,
    check_recovery_policy, retry_payment, generate_payment_link,
    send_recovery_message, schedule_retry, escalate_case, stop_recovery,
    record_audit_event,
)
from policies.guardrails import RecoveryGuardrails
from agents.decision_engine import deterministic_decision, llm_decision


class RecoveryAgent:
    """Autonomous payment recovery agent.
    
    Workflow: Detect → Diagnose → Decide → Act → Verify → Measure
    """

    def __init__(self, db: Session):
        self.db = db
        settings = db.query(DemoSettings).first()
        self.settings = settings
        self.guardrails = RecoveryGuardrails(
            retry_limit=settings.retry_limit if settings else 3,
            message_limit=settings.message_limit if settings else 2,
            autonomous_amount_limit=settings.autonomous_amount_limit if settings else 10000.0,
        )

    async def process_payment(self, payment_id: str) -> dict:
        """Process a single failed payment through the recovery pipeline."""
        timeline = []
        
        def log(message, status="info"):
            timeline.append({
                "timestamp": datetime.utcnow().isoformat(),
                "message": message,
                "status": status,
            })

        # Step 1: Detect - Get payment details
        log("Analyzing payment...")
        payment = self.db.query(Payment).filter(Payment.id == payment_id).first()
        if not payment:
            log("Payment not found", "error")
            return {"success": False, "error": "Payment not found", "timeline": timeline}
        
        payment_data = get_payment_details(self.db, payment_id)
        log(f"Payment details retrieved: ₹{payment.amount:,.2f} via {payment.payment_method}")

        # Step 2: Diagnose - Classify failure and get customer history
        log("Classifying failure...")
        failure_data = classify_failure(payment)
        log(f"Failure classified: {failure_data['failure_category']} ({failure_data['type']})")

        log("Retrieving customer history...")
        customer_data = get_customer_history(self.db, payment.customer_id)
        if "error" not in customer_data:
            log(f"Customer: {customer_data['customer_name']} - {customer_data['success_rate']}% success rate")
        else:
            customer_data = {"customer_name": payment.customer_name, "success_rate": 0, "total_payments": 0, "successful_payments": 0, "failed_payments": 0}
            log("Customer history unavailable", "warning")

        # Step 3: Decide - Check policies and make decision
        log("Checking recovery policy...")
        policy_data = check_recovery_policy(self.db, payment_id)
        log(f"Policy check: {'Allowed' if policy_data['allowed'] else 'Blocked'} - {policy_data['reason']}")

        # Record analysis audit event
        record_audit_event(
            self.db, payment_id, "ANALYZE_PAYMENT",
            reason=f"Analyzed: {failure_data['failure_category']} failure, ₹{payment.amount:,.2f}",
            tool="analyze_payment", result="completed",
            policy=policy_data['reason'], status="analyzed"
        )

        # Try LLM decision first, fall back to deterministic
        log("AI agent reasoning...")
        decision = await llm_decision(payment_data, customer_data, failure_data, policy_data)
        
        if decision:
            log(f"AI decision: {decision['action']} (confidence: {decision.get('confidence', 0)*100:.0f}%)")
            ai_source = "llm"
        else:
            decision = deterministic_decision(payment, policy_data)
            log(f"Decision: {decision['action']} (confidence: {decision.get('confidence', 0)*100:.0f}%)")
            ai_source = "deterministic"

        # CRITICAL: Enforce guardrails regardless of AI decision
        decision = self._enforce_guardrails(payment, decision)

        # Update payment with AI analysis
        payment.ai_diagnosis = f"{failure_data['description']}. {decision['reason']}"
        payment.ai_confidence = decision.get("confidence", 0)
        payment.ai_recommendation = decision["action"]
        payment.requires_human_approval = decision.get("requires_human", False)
        payment.recovery_started_at = datetime.utcnow()

        # Step 4: Act - Execute the selected action
        log(f"Executing action: {decision['action']}...")
        action_result = self._execute_action(payment_id, decision)
        
        if action_result.get("success") or action_result.get("status") in ("escalated", "stopped", "scheduled"):
            log(f"Action completed: {action_result.get('message', action_result.get('status', 'done'))}", "success")
        elif action_result.get("policy_blocked"):
            log(f"Action blocked by policy: {action_result.get('error', '')}", "warning")
        else:
            log(f"Action result: {action_result.get('message', action_result.get('error', 'unknown'))}", 
                "success" if action_result.get("success") else "warning")

        # Step 5: Verify - Check outcome
        self.db.refresh(payment)
        recovered = payment.recovered_amount or 0
        if recovered > 0:
            log(f"₹{recovered:,.2f} revenue recovered!", "success")
        
        self.db.commit()

        return {
            "success": True,
            "payment_id": payment_id,
            "decision": decision,
            "action_result": action_result,
            "ai_source": ai_source,
            "recovered_amount": recovered,
            "timeline": timeline,
            "payment_status": payment.status,
            "recovery_status": payment.recovery_status,
        }

    def _enforce_guardrails(self, payment, decision: dict) -> dict:
        """Enforce deterministic guardrails over any AI decision."""
        # Already recovered - override any action
        ar = self.guardrails.check_already_recovered(payment)
        if not ar.allowed:
            return {
                "action": "STOP",
                "reason": ar.reason,
                "confidence": 1.0,
                "requires_human": False,
                "evidence": [ar.reason],
                "guardrail_override": True,
            }
        
        # Invalid payment
        iv = self.guardrails.check_invalid_payment(payment)
        if not iv.allowed:
            return {
                "action": "ESCALATE",
                "reason": iv.reason,
                "confidence": 1.0,
                "requires_human": True,
                "evidence": [iv.reason],
                "guardrail_override": True,
            }
        
        # High value - must escalate
        hv = self.guardrails.check_high_value(payment)
        if not hv.allowed and decision["action"] not in ("ESCALATE", "STOP"):
            return {
                "action": "ESCALATE",
                "reason": hv.reason,
                "confidence": 1.0,
                "requires_human": True,
                "evidence": [hv.reason, f"AI wanted: {decision['action']}"],
                "guardrail_override": True,
            }
        
        # Retry limit
        if decision["action"] == "RETRY_PAYMENT":
            rl = self.guardrails.check_retry_limit(payment)
            if not rl.allowed:
                return {
                    "action": "STOP",
                    "reason": rl.reason,
                    "confidence": 1.0,
                    "requires_human": False,
                    "evidence": [rl.reason],
                    "guardrail_override": True,
                }
        
        # Message limit
        if decision["action"] == "SEND_REMINDER":
            ml = self.guardrails.check_message_limit(payment)
            if not ml.allowed:
                return {
                    "action": "STOP",
                    "reason": ml.reason,
                    "confidence": 1.0,
                    "requires_human": False,
                    "evidence": [ml.reason],
                    "guardrail_override": True,
                }
        
        return decision

    def _execute_action(self, payment_id: str, decision: dict) -> dict:
        """Execute the decided recovery action using the appropriate tool."""
        action = decision["action"]
        reason = decision.get("reason", "")

        if action == "RETRY_PAYMENT":
            return retry_payment(self.db, payment_id)
        elif action == "GENERATE_PAYMENT_LINK":
            return generate_payment_link(self.db, payment_id)
        elif action == "SEND_REMINDER":
            return send_recovery_message(self.db, payment_id, "email")
        elif action == "SCHEDULE_RETRY":
            return schedule_retry(self.db, payment_id)
        elif action == "ESCALATE":
            return escalate_case(self.db, payment_id, reason)
        elif action == "STOP":
            return stop_recovery(self.db, payment_id, reason)
        else:
            return escalate_case(self.db, payment_id, f"Unknown action: {action}")

    async def process_batch(self, limit: int = 0) -> dict:
        """Process all failed payments in batch."""
        query = self.db.query(Payment).filter(
            Payment.status == "failed",
            Payment.recovery_status.in_(["pending", "failed"]),
        )
        
        if limit > 0:
            failed_payments = query.limit(limit).all()
        else:
            failed_payments = query.all()
        
        results = {
            "total_analyzed": len(failed_payments),
            "at_risk": 0,
            "eligible": 0,
            "actioned": 0,
            "recovered_count": 0,
            "recovered_amount": 0.0,
            "escalated": 0,
            "stopped": 0,
            "failed": 0,
            "revenue_at_risk": 0.0,
            "timeline": [],
            "details": [],
        }
        
        for payment in failed_payments:
            results["at_risk"] += 1
            results["revenue_at_risk"] += payment.amount
            
            # Check eligibility
            policy = self.guardrails.check_all_policies(payment)
            if policy.allowed:
                results["eligible"] += 1
            
            # Process
            try:
                result = await self.process_payment(payment.id)
                results["actioned"] += 1
                results["details"].append({
                    "payment_id": payment.id,
                    "amount": payment.amount,
                    "decision": result.get("decision", {}).get("action", "UNKNOWN"),
                    "recovered": result.get("recovered_amount", 0),
                    "status": result.get("recovery_status", "unknown"),
                })
                
                # Refresh to get latest state
                self.db.refresh(payment)
                
                if payment.recovery_status == "recovered":
                    results["recovered_count"] += 1
                    results["recovered_amount"] += payment.recovered_amount or 0
                elif payment.recovery_status == "escalated":
                    results["escalated"] += 1
                elif payment.recovery_status == "stopped":
                    results["stopped"] += 1
                elif payment.recovery_status == "failed":
                    results["failed"] += 1
                    
                results["timeline"].extend(result.get("timeline", []))
            except Exception as e:
                results["failed"] += 1
                results["details"].append({
                    "payment_id": payment.id,
                    "error": str(e),
                })
        
        # Calculate rates
        if results["revenue_at_risk"] > 0:
            results["recovery_rate"] = round(results["recovered_amount"] / results["revenue_at_risk"] * 100, 1)
        else:
            results["recovery_rate"] = 0
        
        if results["actioned"] > 0:
            results["intervention_success_rate"] = round(results["recovered_count"] / results["actioned"] * 100, 1)
        else:
            results["intervention_success_rate"] = 0
        
        return results

    async def run_demo_scenario(self) -> dict:
        """Run a curated demo showcasing all recovery scenarios."""
        results = {"scenarios": [], "timeline": []}
        
        # Get sample payments for each scenario
        # Scenario 1: Bank timeout → Retry success
        timeout_payment = self.db.query(Payment).filter(
            Payment.failure_category == "bank_timeout",
            Payment.status == "failed",
            Payment.attempt_count < 3,
            Payment.recovery_status == "pending",
            Payment.amount <= 10000,
        ).first()
        
        if timeout_payment:
            # Force success for demo
            r = await self.process_payment(timeout_payment.id)
            results["scenarios"].append({"name": "Transient Failure → Retry", "result": r})
        
        # Scenario 2: Auth failure → Payment link
        auth_payment = self.db.query(Payment).filter(
            Payment.failure_category == "authentication_failure",
            Payment.status == "failed",
            Payment.recovery_status == "pending",
            Payment.amount <= 10000,
        ).first()
        
        if auth_payment:
            r = await self.process_payment(auth_payment.id)
            results["scenarios"].append({"name": "Auth Failure → Payment Link", "result": r})
        
        # Scenario 3: Repeated failure → Stop
        repeated_payment = self.db.query(Payment).filter(
            Payment.status == "failed",
            Payment.attempt_count >= 3,
            Payment.recovery_status == "pending",
        ).first()
        
        if repeated_payment:
            r = await self.process_payment(repeated_payment.id)
            results["scenarios"].append({"name": "Repeated Failure → Stop", "result": r})
        
        # Scenario 4: High value → Escalate
        high_value = self.db.query(Payment).filter(
            Payment.status == "failed",
            Payment.amount > 10000,
            Payment.recovery_status == "pending",
        ).first()
        
        if high_value:
            r = await self.process_payment(high_value.id)
            results["scenarios"].append({"name": "High Value → Escalate", "result": r})
        
        # Scenario 5: Insufficient funds → Reminder
        funds_payment = self.db.query(Payment).filter(
            Payment.failure_category == "insufficient_funds",
            Payment.status == "failed",
            Payment.recovery_status == "pending",
            Payment.amount <= 10000,
        ).first()
        
        if funds_payment:
            r = await self.process_payment(funds_payment.id)
            results["scenarios"].append({"name": "Insufficient Funds → Reminder", "result": r})
        
        return results
