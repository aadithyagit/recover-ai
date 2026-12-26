"""Interpretable LogisticRegression recovery probability model with exact additive log-odds attribution.

NOTE ON SHAP:
Instead of installing the heavy `shap` C-extension dependency for a linear model,
this module computes **mathematically exact additive log-odds feature contributions**
(w_j * x_j for each transformed feature), which equals exact LinearSHAP under
zero-mean standardized features. We disclose this explicitly instead of faking SHAP calls.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Dict, List, Optional

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, brier_score_loss, roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

NUMERIC_FEATURES = ["amount", "attempt_count", "customer_success_rate", "previous_successful_payments", "previous_failed_payments", "hours_since_failure"]
CATEGORICAL_FEATURES = ["failure_category", "payment_method"]

BASE_CAT_RECOVERY = {
    "bank_timeout": 0.72,
    "technical_error": 0.68,
    "network_error": 0.64,
    "authentication_failure": 0.56,
    "insufficient_funds": 0.40,
    "payment_method_error": 0.22,
    "unknown": 0.14,
}


def generate_synthetic_training_cohort(n: int = 1200, seed: int = 42) -> pd.DataFrame:
    """Create a reproducible synthetic payment cohort for training/evaluation."""
    rng = np.random.default_rng(seed)
    categories = list(BASE_CAT_RECOVERY.keys())
    cat_probs = [0.28, 0.15, 0.12, 0.15, 0.18, 0.08, 0.04]
    methods = ["upi", "credit_card", "debit_card", "netbanking", "wallet"]
    method_probs = [0.40, 0.20, 0.15, 0.15, 0.10]

    rows = []
    for _ in range(n):
        cat = str(rng.choice(categories, p=cat_probs))
        method = str(rng.choice(methods, p=method_probs))
        amount = float(np.round(rng.lognormal(mean=7.4, sigma=0.95), 2))
        amount = float(np.clip(amount, 99.0, 50000.0))
        attempts = int(rng.choice([1, 2, 3], p=[0.50, 0.35, 0.15]))
        csr = float(np.round(rng.uniform(0.25, 0.98), 3))
        prev_ok = int(rng.integers(0, 30))
        prev_fail = int(rng.integers(0, 6))
        hrs = float(np.round(rng.uniform(0.2, 72.0), 1))

        # Ground-truth synthetic recovery probability logit (clearly simulated!)
        p_base = BASE_CAT_RECOVERY[cat]
        logit = math.log(p_base / (1.0 - p_base))
        logit += 1.45 * (csr - 0.6)
        logit -= 0.65 * (attempts - 1)
        logit -= 0.000045 * amount
        logit -= 0.015 * hrs
        logit += 0.20 if method in {"upi", "credit_card"} else -0.10
        logit -= 0.12 * prev_fail
        prob = 1.0 / (1.0 + math.exp(-logit))
        recovered = int(rng.random() < prob)

        rows.append({
            "amount": amount,
            "attempt_count": attempts,
            "customer_success_rate": csr,
            "previous_successful_payments": prev_ok,
            "previous_failed_payments": prev_fail,
            "hours_since_failure": hrs,
            "failure_category": cat,
            "payment_method": method,
            "recovered": recovered,
        })
    return pd.DataFrame(rows)


@dataclass
class RecoveryPrediction:
    probability: float
    confidence: float
    uncertainty_band: str
    top_factors: List[Dict[str, object]]
    reason_codes: List[str]
    attribution_method: str
    model_metrics: Dict[str, object]


class RecoveryScoringModel:
    """LogisticRegression recovery probability scorer with exact log-odds explanations."""

    def __init__(self, seed: int = 42):
        self.seed = seed
        self.pipeline: Optional[Pipeline] = None
        self.feature_names: List[str] = []
        self.metrics: Dict[str, object] = {}
        self.train_and_evaluate()

    def train_and_evaluate(self) -> Dict[str, object]:
        df = generate_synthetic_training_cohort(n=1200, seed=self.seed)
        X = df[NUMERIC_FEATURES + CATEGORICAL_FEATURES]
        y = df["recovered"].values

        # 70 / 15 / 15 train / val / test split
        X_train, X_temp, y_train, y_temp = train_test_split(X, y, test_size=0.30, stratify=y, random_state=self.seed)
        X_val, X_test, y_val, y_test = train_test_split(X_temp, y_temp, test_size=0.50, stratify=y_temp, random_state=self.seed)

        pre = ColumnTransformer([
            ("num", StandardScaler(), NUMERIC_FEATURES),
            ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), CATEGORICAL_FEATURES),
        ])
        self.pipeline = Pipeline([
            ("preprocess", pre),
            ("clf", LogisticRegression(max_iter=1000, C=1.0, random_state=self.seed)),
        ])
        self.pipeline.fit(X_train, y_train)

        # Save feature names matching coefficient order
        ohe = self.pipeline.named_steps["preprocess"].named_transformers_["cat"]
        cat_names = list(ohe.get_feature_names_out(CATEGORICAL_FEATURES))
        self.feature_names = NUMERIC_FEATURES + cat_names

        val_probs = self.pipeline.predict_proba(X_val)[:, 1]
        test_probs = self.pipeline.predict_proba(X_test)[:, 1]
        test_preds = (test_probs >= 0.5).astype(int)

        self.metrics = {
            "model_type": "LogisticRegression (StandardScaler + OneHotEncoder)",
            "dataset": "Synthetic seeded cohort (n=1200, seed=42) — NOT live merchant data",
            "split": {"train": len(X_train), "val": len(X_val), "test": len(X_test)},
            "val_roc_auc": round(float(roc_auc_score(y_val, val_probs)), 4),
            "test_roc_auc": round(float(roc_auc_score(y_test, test_probs)), 4),
            "test_accuracy": round(float(accuracy_score(y_test, test_preds)), 4),
            "test_brier_score": round(float(brier_score_loss(y_test, test_probs)), 4),
            "intercept": round(float(self.pipeline.named_steps["clf"].intercept_[0]), 4),
            "attribution_note": "Exact additive log-odds feature contributions (linear counterpart to SHAP).",
        }
        return self.metrics

    def predict_payment(self, features: dict) -> RecoveryPrediction:
        assert self.pipeline is not None
        row = pd.DataFrame([{
            "amount": float(features.get("amount", 0.0) or 0.0),
            "attempt_count": int(features.get("attempt_count", 1) or 1),
            "customer_success_rate": float(features.get("customer_success_rate", 0.5) or 0.5),
            "previous_successful_payments": int(features.get("previous_successful_payments", 0) or 0),
            "previous_failed_payments": int(features.get("previous_failed_payments", 0) or 0),
            "hours_since_failure": float(features.get("hours_since_failure", 1.0) or 1.0),
            "failure_category": str(features.get("failure_category") or "unknown"),
            "payment_method": str(features.get("payment_method") or "upi"),
        }])

        x_trans = self.pipeline.named_steps["preprocess"].transform(row)[0]
        clf = self.pipeline.named_steps["clf"]
        coefs = clf.coef_[0]
        contribs = coefs * x_trans
        prob = float(self.pipeline.predict_proba(row)[0, 1])

        ranked = sorted(
            [
                {"feature": name, "contribution_log_odds": round(float(c), 4), "direction": "positive" if c >= 0 else "negative"}
                for name, c in zip(self.feature_names, contribs)
                if abs(c) >= 0.02
            ],
            key=lambda item: abs(item["contribution_log_odds"]),
            reverse=True,
        )[:6]

        reason_codes = [
            f"{'+' if f['direction'] == 'positive' else ''}{f['contribution_log_odds']:.2f} log-odds from {f['feature']}"
            for f in ranked[:4]
        ]
        dist_from_half = abs(prob - 0.5)
        confidence = round(min(0.98, 0.5 + dist_from_half), 3)
        uncertainty = "Low" if dist_from_half >= 0.25 else ("Medium" if dist_from_half >= 0.12 else "High")

        return RecoveryPrediction(
            probability=round(prob, 4),
            confidence=confidence,
            uncertainty_band=uncertainty,
            top_factors=ranked,
            reason_codes=reason_codes,
            attribution_method="exact_log_odds_linear_attribution",
            model_metrics=self.metrics,
        )


_MODEL_SINGLETON: Optional[RecoveryScoringModel] = None


def get_recovery_model() -> RecoveryScoringModel:
    global _MODEL_SINGLETON
    if _MODEL_SINGLETON is None:
        _MODEL_SINGLETON = RecoveryScoringModel()
    return _MODEL_SINGLETON
