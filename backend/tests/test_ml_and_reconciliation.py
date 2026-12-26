"""Tests for interpretable ML model, strategy benchmark, reconciliation, policy validation, and merchant isolation."""

import os
import sys
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database.db import Base, get_db
from database.models import MerchantPolicy, Payment
from main import app
from ml.recovery_model import get_recovery_model
from ml.strategy_benchmark import run_strategy_comparison
from services.reconciliation import export_reconciliation_csv, reconcile_ledger, seed_synthetic_gateway_events
from services.security import hash_api_key, mask_email, mask_phone


def _make_session():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    return sessionmaker(bind=engine)()


def test_ml_model_metrics_and_attribution():
    model = get_recovery_model()
    assert 0.55 <= model.metrics["test_roc_auc"] <= 1.0
    pred = model.predict_payment({
        "amount": 1200.0,
        "attempt_count": 1,
        "customer_success_rate": 0.90,
        "previous_successful_payments": 10,
        "previous_failed_payments": 0,
        "hours_since_failure": 0.5,
        "failure_category": "bank_timeout",
        "payment_method": "upi",
    })
    assert 0.0 <= pred.probability <= 1.0
    assert pred.top_factors
    assert pred.attribution_method == "exact_log_odds_linear_attribution"


def test_strategy_benchmark_compares_four_strategies():
    bench = run_strategy_comparison(n_cohort=120, seed=7)
    assert set(bench["strategies"].keys()) == {"fixed_retry", "rule_based", "ml_assisted", "ai_with_guardrails"}
    assert bench["strategies"]["ai_with_guardrails"]["guardrail_overrides"] >= 0
    assert "SYNTHETIC SIMULATION" in bench["assumptions"]


def test_reconciliation_detects_all_discrepancy_types_and_exports_csv():
    db = _make_session()
    for i in range(6):
        db.add(Payment(
            id=f"pay_r{i}",
            merchant_id="merch_demo",
            customer_id=f"c{i}",
            customer_name=f"User {i}",
            amount=1000.0 + i * 100,
            payment_method="upi",
            status="failed" if i == 5 else "success",
            recovery_status="in_progress" if i == 5 else "not_applicable",
        ))
    db.commit()
    seed_synthetic_gateway_events(db, merchant_id="merch_demo")
    report = reconcile_ledger(db, merchant_id="merch_demo")
    types = set(report["counts_by_type"].keys())
    assert "missing_gateway_record" in types
    assert "missing_internal_record" in types
    assert "amount_mismatch" in types
    assert "status_mismatch" in types
    assert "duplicate_gateway_record" in types
    assert "unresolved_recovery_attempt" in types

    csv_out = export_reconciliation_csv(report)
    assert "type,severity,payment_id,detail" in csv_out


def test_pii_masking_helpers():
    assert mask_email("aadithya@example.com") == "a***a@example.com"
    assert mask_phone("+919876543210").endswith("3210")
    assert "987654" not in mask_phone("+919876543210")


def test_multi_merchant_isolation_and_policy_validation(tmp_path):
    db_file = tmp_path / "iso_test.db"
    engine = create_engine(f"sqlite:///{db_file.as_posix()}", connect_args={"check_same_thread": False})
    TestingSession = sessionmaker(bind=engine)
    Base.metadata.create_all(bind=engine)

    db = TestingSession()
    db.add(MerchantPolicy(merchant_id="merch_a", merchant_name="Alpha", api_key_hash=hash_api_key("key-alpha")))
    db.add(MerchantPolicy(merchant_id="merch_b", merchant_name="Beta", api_key_hash=hash_api_key("key-beta")))
    db.add(Payment(id="pay_alpha_1", merchant_id="merch_a", customer_id="ca", customer_name="A", amount=500.0, payment_method="upi", status="failed"))
    db.add(Payment(id="pay_beta_1", merchant_id="merch_b", customer_id="cb", customer_name="B", amount=700.0, payment_method="card", status="failed"))
    db.commit()
    db.close()

    def _override():
        s = TestingSession()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = _override
    try:
        client = TestClient(app)
        a_list = client.get("/api/payments", headers={"X-Merchant-API-Key": "key-alpha"})
        assert a_list.status_code == 200
        ids_a = [p["id"] for p in a_list.json()["payments"]]
        assert ids_a == ["pay_alpha_1"]

        # Cross-merchant header spoofing blocked with 403
        spoof = client.get("/api/payments", headers={"X-Merchant-API-Key": "key-alpha", "X-Merchant-ID": "merch_b"})
        assert spoof.status_code == 403

        # Unsafe policy removing ESCALATE/STOP rejected
        bad_pol = client.put(
            "/api/settings/policy",
            headers={"X-Merchant-API-Key": "key-alpha"},
            json={"merchant_name": "Alpha", "retry_limit": 3, "message_limit": 2, "autonomous_amount_limit": 5000, "recovery_window_hours": 48, "allowed_actions": ["RETRY_PAYMENT"]},
        )
        assert bad_pol.status_code == 400
    finally:
        app.dependency_overrides.clear()
