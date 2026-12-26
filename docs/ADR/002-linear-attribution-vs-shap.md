# ADR 002: Exact Linear Log-Odds Attribution Instead of Heavy SHAP Dependency

- **Status:** Accepted
- **Date:** 2026-12-26

## Context
Our portfolio audit flagged SHAP claims without implemented SHAP code. For a standardized `LogisticRegression` model, installing the heavy `shap` package introduces C-extension build weight while computing the exact same additive linear contributions.

## Decision
Compute **exact additive log-odds feature contributions** (`w_j * x_j` over standardized numeric + one-hot categorical features) directly from the trained `scikit-learn` pipeline, and document honestly that it is the exact linear counterpart to LinearSHAP (without claiming `shap` library usage unless a tree/kernel model requires it).
