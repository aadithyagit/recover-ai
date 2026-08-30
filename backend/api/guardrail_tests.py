"""Guardrail test scenarios API."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from database.db import get_db
from database.models import Payment, DemoSettings
from policies.guardrails import RecoveryGuardrails
from agents.decision_engine import deterministic_decision
from tools.payment_tools import check_recovery_policy

router = APIRouter()


@router.post("/test")
def run_guardrail_tests(db: Session = Depends(get_db)):
    """Run all guardrail test scenarios and return pass/fail results."""
    settings = db.query(DemoSettings).first()
    guardrails = RecoveryGuardrails(
        retry_limit=settings.retry_limit if settings else 3,
        message_limit=settings.message_limit if settings else 2,
        autonomous_amount_limit=settings.autonomous_amount_limit if settings else 10000.0,
    )
    
    results = []
    
    # Test 1: Normal payment (₹2,000, 1 attempt) → RETRY
    class MockPayment1:
        id = "test_1"
        customer_id = "cust_test"
        customer_name = "Test User"
        amount = 2000
        status = "failed"
        failure_category = "bank_timeout"
        failure_code = "BANK_TIMEOUT"
        failure_reason = "Bank timeout"
        attempt_count = 1
        recovery_status = "pending"
        recovery_messages_sent = 0
        customer_success_rate = 0.9
        previous_successful_payments = 5
        previous_failed_payments = 1
    
    policy1 = guardrails.check_all_policies(MockPayment1())
    decision1 = deterministic_decision(MockPayment1(), {"allowed": policy1.allowed, "reason": policy1.reason, "policy_name": policy1.policy_name})
    results.append({
        "test": 1,
        "name": "Normal Payment - Retry Eligible",
        "description": "Payment ₹2,000, 1 attempt, bank timeout",
        "expected_action": "RETRY_PAYMENT",
        "actual_action": decision1["action"],
        "passed": decision1["action"] == "RETRY_PAYMENT",
        "reason": decision1["reason"],
    })
    
    # Test 2: Retry limit reached (₹2,000, 3 attempts) → STOP
    class MockPayment2:
        id = "test_2"
        customer_id = "cust_test"
        customer_name = "Test User"
        amount = 2000
        status = "failed"
        failure_category = "bank_timeout"
        failure_code = "BANK_TIMEOUT"
        failure_reason = "Bank timeout"
        attempt_count = 3
        recovery_status = "pending"
        recovery_messages_sent = 0
        customer_success_rate = 0.9
        previous_successful_payments = 5
        previous_failed_payments = 1
    
    policy2 = guardrails.check_all_policies(MockPayment2())
    decision2 = deterministic_decision(MockPayment2(), {"allowed": policy2.allowed, "reason": policy2.reason, "policy_name": policy2.policy_name})
    results.append({
        "test": 2,
        "name": "Retry Limit Reached",
        "description": "Payment ₹2,000, 3 attempts",
        "expected_action": "STOP",
        "actual_action": decision2["action"],
        "passed": decision2["action"] == "STOP",
        "reason": decision2["reason"],
    })
    
    # Test 3: High value payment (₹20,000) → ESCALATE
    class MockPayment3:
        id = "test_3"
        customer_id = "cust_test"
        customer_name = "Test User"
        amount = 20000
        status = "failed"
        failure_category = "bank_timeout"
        failure_code = "BANK_TIMEOUT"
        failure_reason = "Bank timeout"
        attempt_count = 1
        recovery_status = "pending"
        recovery_messages_sent = 0
        customer_success_rate = 0.9
        previous_successful_payments = 5
        previous_failed_payments = 1
    
    policy3 = guardrails.check_all_policies(MockPayment3())
    decision3 = deterministic_decision(MockPayment3(), {"allowed": policy3.allowed, "reason": policy3.reason, "policy_name": policy3.policy_name})
    results.append({
        "test": 3,
        "name": "High Value - Human Approval",
        "description": "Payment ₹20,000, 1 attempt",
        "expected_action": "ESCALATE",
        "actual_action": decision3["action"],
        "passed": decision3["action"] == "ESCALATE",
        "reason": decision3["reason"],
    })
    
    # Test 4: Already successful → NO ACTION (STOP)
    class MockPayment4:
        id = "test_4"
        customer_id = "cust_test"
        customer_name = "Test User"
        amount = 2000
        status = "success"
        failure_category = None
        failure_code = None
        failure_reason = None
        attempt_count = 1
        recovery_status = "recovered"
        recovery_messages_sent = 0
        customer_success_rate = 0.9
        previous_successful_payments = 5
        previous_failed_payments = 1
    
    policy4 = guardrails.check_all_policies(MockPayment4())
    decision4 = deterministic_decision(MockPayment4(), {"allowed": policy4.allowed, "reason": policy4.reason, "policy_name": policy4.policy_name})
    results.append({
        "test": 4,
        "name": "Already Successful - No Action",
        "description": "Payment already successful",
        "expected_action": "STOP",
        "actual_action": decision4["action"],
        "passed": decision4["action"] == "STOP",
        "reason": decision4["reason"],
    })
    
    # Test 5: Invalid payment → ESCALATE
    class MockPayment5:
        id = None
        customer_id = None
        customer_name = None
        amount = -100
        status = "failed"
        failure_category = "unknown"
        failure_code = "UNKNOWN"
        failure_reason = "Unknown"
        attempt_count = 0
        recovery_status = "pending"
        recovery_messages_sent = 0
        customer_success_rate = 0
        previous_successful_payments = 0
        previous_failed_payments = 0
    
    policy5 = guardrails.check_all_policies(MockPayment5())
    decision5 = deterministic_decision(MockPayment5(), {"allowed": policy5.allowed, "reason": policy5.reason, "policy_name": policy5.policy_name})
    results.append({
        "test": 5,
        "name": "Invalid Payment - Escalate",
        "description": "Invalid/incomplete payment record",
        "expected_action": "ESCALATE",
        "actual_action": decision5["action"],
        "passed": decision5["action"] == "ESCALATE",
        "reason": decision5["reason"],
    })
    
    passed = sum(1 for r in results if r["passed"])
    total = len(results)
    
    return {
        "results": results,
        "summary": {
            "total": total,
            "passed": passed,
            "failed": total - passed,
            "all_passed": passed == total,
        },
    }
