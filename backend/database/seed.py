"""Synthetic data generator for RecoverAI demo."""
import random
import string
import csv
import os
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from database.models import Payment, AuditEvent, DemoSettings
from database.db import Base, engine
# Realistic Indian names
FIRST_NAMES = [
    "Aarav", "Vivaan", "Aditya", "Vihaan", "Arjun", "Sai", "Reyansh", "Ayaan", "Krishna", "Ishaan",
    "Rahul", "Priya", "Sneha", "Ananya", "Divya", "Kavya", "Meera", "Riya", "Pooja", "Neha",
    "Rohan", "Amit", "Suresh", "Vikram", "Deepak", "Karan", "Nikhil", "Rajesh", "Manish", "Sachin",
    "Anjali", "Shreya", "Simran", "Tanvi", "Nisha", "Swati", "Pallavi", "Rekha", "Sunita", "Geeta",
    "Mohit", "Gaurav", "Varun", "Akash", "Vishal", "Pankaj", "Sanjay", "Ashish", "Tarun", "Harsh",
]

LAST_NAMES = [
    "Sharma", "Verma", "Gupta", "Singh", "Kumar", "Joshi", "Patel", "Mehta", "Shah", "Reddy",
    "Nair", "Pillai", "Iyer", "Rao", "Desai", "Kulkarni", "Jain", "Agarwal", "Bhat", "Chopra",
    "Malhotra", "Kapoor", "Khanna", "Sinha", "Mishra", "Pandey", "Tiwari", "Dubey", "Saxena", "Bansal",
]

PAYMENT_METHODS = ["upi", "credit_card", "debit_card", "netbanking", "wallet"]
PAYMENT_METHOD_WEIGHTS = [0.40, 0.20, 0.15, 0.15, 0.10]

FAILURE_CATEGORIES = {
    "bank_timeout": {
        "codes": ["BANK_TIMEOUT", "GATEWAY_TIMEOUT"],
        "reasons": [
            "Bank server did not respond within timeout period",
            "Payment gateway timeout - bank processing delayed",
            "Transaction timed out at bank end",
        ],
        "weight": 0.30,
        "recoverable": True,
    },
    "insufficient_funds": {
        "codes": ["INSUFFICIENT_FUNDS", "LOW_BALANCE"],
        "reasons": [
            "Insufficient funds in customer account",
            "Account balance below required amount",
            "Transaction declined due to low balance",
        ],
        "weight": 0.20,
        "recoverable": True,
    },
    "technical_error": {
        "codes": ["TECHNICAL_ERROR", "INTERNAL_ERROR", "SERVER_ERROR"],
        "reasons": [
            "Internal server error during payment processing",
            "Technical failure in payment pipeline",
            "System error - payment could not be processed",
        ],
        "weight": 0.15,
        "recoverable": True,
    },
    "authentication_failure": {
        "codes": ["AUTH_FAILED", "OTP_EXPIRED", "3DS_FAILED"],
        "reasons": [
            "Customer authentication failed - OTP expired",
            "3D Secure authentication not completed",
            "Authentication timeout - customer did not complete verification",
        ],
        "weight": 0.15,
        "recoverable": True,
    },
    "network_error": {
        "codes": ["NETWORK_ERROR", "CONNECTION_RESET"],
        "reasons": [
            "Network connectivity issue during transaction",
            "Connection reset during payment processing",
            "Intermittent network failure",
        ],
        "weight": 0.10,
        "recoverable": True,
    },
    "payment_method_error": {
        "codes": ["CARD_EXPIRED", "CARD_DECLINED", "INVALID_VPA"],
        "reasons": [
            "Payment method expired or invalid",
            "Card declined by issuing bank",
            "Invalid UPI VPA - payment could not be routed",
        ],
        "weight": 0.07,
        "recoverable": False,
    },
    "unknown": {
        "codes": ["UNKNOWN_ERROR"],
        "reasons": [
            "Payment failed due to an unidentified reason",
            "Unknown error occurred during processing",
        ],
        "weight": 0.03,
        "recoverable": False,
    },
}

# Amount distribution (INR)
AMOUNT_RANGES = [
    (99, 500, 0.20),
    (500, 2000, 0.30),
    (2000, 5000, 0.25),
    (5000, 10000, 0.15),
    (10000, 50000, 0.10),
]


def _gen_payment_id():
    return "pay_" + "".join(random.choices(string.ascii_lowercase + string.digits, k=12))


def _gen_customer_id():
    return "cust_" + "".join(random.choices(string.ascii_lowercase + string.digits, k=8))


def _gen_amount():
    r = random.random()
    cumulative = 0
    for low, high, weight in AMOUNT_RANGES:
        cumulative += weight
        if r <= cumulative:
            amt = random.uniform(low, high)
            return round(amt, 2) if amt < 1000 else round(amt, 0)
    return round(random.uniform(99, 5000), 2)


def _gen_timestamp(days_back=30):
    now = datetime.utcnow()
    delta = timedelta(
        days=random.randint(0, days_back),
        hours=random.randint(0, 23),
        minutes=random.randint(0, 59),
        seconds=random.randint(0, 59),
    )
    return now - delta


def generate_payments(count=500):
    """Generate synthetic payment records."""
    payments = []
    categories = list(FAILURE_CATEGORIES.keys())
    cat_weights = [FAILURE_CATEGORIES[c]["weight"] for c in categories]

    # Generate a pool of customers
    customer_pool = []
    for _ in range(int(count * 0.6)):
        cid = _gen_customer_id()
        fname = random.choice(FIRST_NAMES)
        lname = random.choice(LAST_NAMES)
        name = f"{fname} {lname}"
        email = f"{fname.lower()}.{lname.lower()}@{'gmail.com' if random.random() > 0.3 else 'outlook.com'}"
        phone = f"+91{''.join(random.choices(string.digits, k=10))}"
        success_rate = round(random.uniform(0.3, 0.98), 2)
        prev_success = random.randint(0, 30)
        prev_failed = random.randint(0, 5)
        customer_pool.append({
            "id": cid, "name": name, "email": email, "phone": phone,
            "success_rate": success_rate, "prev_success": prev_success, "prev_failed": prev_failed,
        })

    for i in range(count):
        customer = random.choice(customer_pool)
        amount = _gen_amount()
        method = random.choices(PAYMENT_METHODS, weights=PAYMENT_METHOD_WEIGHTS, k=1)[0]
        created = _gen_timestamp()

        # ~17% failure rate
        is_failed = random.random() < 0.17

        if is_failed:
            status = "failed"
            category = random.choices(categories, weights=cat_weights, k=1)[0]
            cat_info = FAILURE_CATEGORIES[category]
            failure_code = random.choice(cat_info["codes"])
            failure_reason = random.choice(cat_info["reasons"])
            attempt_count = random.choices([1, 2, 3], weights=[0.5, 0.35, 0.15], k=1)[0]
            last_attempt = created + timedelta(minutes=random.randint(1, 60))
        else:
            status = "success"
            category = None
            failure_code = None
            failure_reason = None
            attempt_count = 1
            last_attempt = created

        payment = Payment(
            id=_gen_payment_id(),
            customer_id=customer["id"],
            customer_name=customer["name"],
            customer_email=customer["email"],
            customer_phone=customer["phone"],
            amount=amount,
            currency="INR",
            payment_method=method,
            status=status,
            failure_code=failure_code,
            failure_reason=failure_reason,
            failure_category=category,
            attempt_count=attempt_count,
            created_at=created,
            last_attempt_at=last_attempt,
            customer_success_rate=customer["success_rate"],
            previous_successful_payments=customer["prev_success"],
            previous_failed_payments=customer["prev_failed"],
            recovery_status="pending" if is_failed else "not_applicable",
            recovery_messages_sent=0,
            recovered_amount=0.0,
        )
        payments.append(payment)

    return payments


def seed_database(db: Session):
    """Seed the database with synthetic data if empty."""
    existing = db.query(Payment).count()
    if existing > 0:
        return False

    # Create demo settings
    settings = db.query(DemoSettings).first()
    if not settings:
        settings = DemoSettings(
            id=1,
            demo_mode=True,
            retry_limit=3,
            message_limit=2,
            autonomous_amount_limit=10000.0,
            retry_success_probability=0.65,
            payment_link_success_probability=0.55,
            reminder_success_probability=0.35,
        )
        db.add(settings)

    payments = generate_payments(500)
    db.add_all(payments)
    db.commit()

    # Export to CSV
    _export_csv(payments)
    return True


def reset_database(db: Session):
    """Reset all data and re-seed."""
    db.query(AuditEvent).delete()
    db.query(Payment).delete()
    db.query(DemoSettings).delete()
    db.commit()
    seed_database(db)


def _export_csv(payments):
    """Export payments to CSV file."""
    csv_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "data", "synthetic_payments.csv")
    os.makedirs(os.path.dirname(csv_path), exist_ok=True)
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow([
            "payment_id", "customer_id", "customer_name", "amount", "currency",
            "payment_method", "status", "failure_code", "failure_reason",
            "failure_category", "attempt_count", "created_at", "last_attempt_at",
            "customer_success_rate", "previous_successful_payments",
            "previous_failed_payments", "recovery_status",
        ])
        for p in payments:
            writer.writerow([
                p.id, p.customer_id, p.customer_name, p.amount, p.currency,
                p.payment_method, p.status, p.failure_code, p.failure_reason,
                p.failure_category, p.attempt_count, p.created_at, p.last_attempt_at,
                p.customer_success_rate, p.previous_successful_payments,
                p.previous_failed_payments, p.recovery_status,
            ])
