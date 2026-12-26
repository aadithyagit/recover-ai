# RecoverAI — AI-Assisted Payment Recovery Platform (Simulation Mode)

[![CI](https://github.com/aadithyagit/recover-ai/actions/workflows/ci.yml/badge.svg)](https://github.com/aadithyagit/recover-ai/actions/workflows/ci.yml)
![Tests](https://img.shields.io/badge/tests-46%20passed-2ea44f)
![Coverage](https://img.shields.io/badge/coverage-65%25%20overall-blue)
![Stack](https://img.shields.io/badge/stack-Next.js%2016%20%2B%20FastAPI%20%2B%20SQLite-009688)
![License](https://img.shields.io/badge/license-MIT-lightgrey)

> **Simulation Notice:** Built originally for **Razorpay AI Builder Internship 2026 — Track 3**. All payments, gateway settlements, and recovery metrics are **synthetic**. No real customer PII or real money ever moves in this platform.

---

## 1. Overview & Problem Statement

Failed payments from bank timeouts, insufficient funds, expired cards, and OTP drops silently erode merchant revenue. Yet giving an LLM direct control over payment retries creates severe financial risk (double charges, retry storms, prompt injection, high-value mistakes).

**RecoverAI** enforces a core fintech principle: **AI/ML recommends; deterministic guardrails decide.**

## 2. Key Implemented Capabilities

- **Razorpay Test-Mode Webhooks (`backend/services/webhook_service.py`):** Constant-time HMAC-SHA256 verification (`X-Razorpay-Signature`), ±300-second replay protection, event normalization (`payment.failed`/`payment.captured`/`refund.processed`), persistent idempotency keys, and out-of-order stale-event protection.
- **SHA-256 Hash-Chained Audit Log (`backend/services/audit_chain.py`):** Append-only canonical hash chain (`prev_hash` → `event_hash`) verified via `GET /api/audit/verify` with tamper-pinpointing.
- **Interpretable ML Recovery Scoring (`backend/ml/recovery_model.py`):** `scikit-learn` `LogisticRegression` trained on a seeded synthetic cohort (`n=1,200`, 70/15/15 split; Test ROC-AUC **`0.7523`**) exposing exact additive log-odds feature contributions (explicitly documented linear counterpart to LinearSHAP — no fake SHAP calls).
- **Payment Lifecycle State Machine (`backend/services/state_machine.py`):** Validates `failed → diagnosed → recovery_scheduled → recovery_attempted → recovered / escalated / stopped` and rejects illegal transitions.
- **Async Job Queue & DLQ (`backend/services/job_queue.py`):** DB-backed queue with bounded retries, exponential backoff + jitter, dead-letter queue (`dead_letter`), and `ToolExecutionLock` idempotency keys preventing duplicate tool execution.
- **8-Scenario Event Replay Simulator (`backend/services/event_simulator.py`):** Duplicate webhook, out-of-order events, delayed stale event, invalid HMAC signature, network failure, temporary gateway failure, repeated failure→DLQ, and worker restart idempotency.
- **Financial Reconciliation (`backend/services/reconciliation.py`):** Compares internal payment ledger against synthetic gateway events to detect missing internal/gateway records, duplicates, amount mismatches, status mismatches, and unresolved recovery attempts, with CSV export.
- **Multi-Merchant Isolation & Policy Bounds (`backend/services/security.py`, `backend/api/settings.py`):** Hashed `X-Merchant-API-Key` scoping, PII masking by default, sliding-window rate limiting, security headers, and policy validation preventing unsafe removal of `ESCALATE`/`STOP`.
- **AI Safety Eval Suite (`backend/tests/test_safety_eval.py`):** Tests malformed LLM JSON, unsupported tool requests, prompt injection via payment metadata, excessive retries, recovered payments, missing customer IDs, negative amounts, and high-value overrides.
- **Next.js Dashboard:** Global **SIMULATION MODE** banner, real hash-chain-verified Audit Explorer (`/audit`), and Reconciliation page (`/reconciliation`).

## 3. Architecture Diagram

```mermaid
flowchart LR
    UI["Next.js Dashboard"] --> API["FastAPI + Rate Limit + Merchant Auth"]
    RZP["Razorpay Test Webhook"] --> HMAC["HMAC + Replay + Idempotency"]
    HMAC --> SM["Lifecycle State Machine"] --> CHAIN["SHA-256 Audit Chain"]
    API --> ML["LogisticRegression Scorer"] --> STR["Strategy + Injection Guard"]
    STR --> GRD["Deterministic Guardrails"] --> Q["Async Queue + Backoff + DLQ"]
    API --> REC["Financial Reconciliation + CSV"]
```

See [ARCHITECTURE.md](ARCHITECTURE.md) for the detailed diagram and design decisions.

## 4. Quick Start (Zero Paid APIs)

```bash
git clone https://github.com/aadithyagit/recover-ai.git
cd recover-ai
cp .env.example .env

# Backend
cd backend
python -m pip install -r requirements.txt
python -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

In a second terminal:
```bash
cd frontend
npm install
npm run dev
```

- Dashboard: `http://localhost:3000`
- FastAPI Swagger Docs: `http://localhost:8000/docs`
- Audit Integrity Check: `http://localhost:8000/api/audit/verify`
- Health / Readiness: `http://localhost:8000/health` | `http://localhost:8000/ready`

## 5. Screenshots (Captured from Live Docker Compose Stack)

| Recovery Dashboard (Synthetic Batch) | SHA-256 Audit Explorer (152/152 Verified) |
|:---:|:---:|
| ![RecoverAI Dashboard](docs/screenshots/dashboard.png) | ![RecoverAI Audit Explorer](docs/screenshots/audit.png) |

| Financial Reconciliation (Synthetic) | Guardrails Verification |
|:---:|:---:|
| ![RecoverAI Reconciliation](docs/screenshots/reconciliation.png) | ![RecoverAI Guardrails](docs/screenshots/guardrails.png) |

## 6. Testing & Verified Metrics

```bash
cd backend
pytest tests/ --cov=. --cov-report=term-missing -q
python ml/strategy_benchmark.py
```

Verified on `2026-12-26`:
- **Backend tests:** **`46 passed in 23.06s`**, **`65%` total backend statement coverage** (`97–100%` on `audit_chain`, `webhook_service`, `job_queue`, `event_simulator`, `reconciliation`, and `recovery_model`).
- **Frontend quality & build:** ESLint **`0` errors / `0` warnings**, Next.js `16.3.3` Turbopack production build clean (all 12 routes compiled).
- **Live Docker Compose stack:** `recoverai-backend` healthy + `recoverai-frontend` HTTP `200`; live batch recovery processed synthetic payments with **`152/152` SHA-256 hash-chained audit records verified intact** (`0` legacy unhashed rows after routing all 7 write paths through `append_chained_audit_event`).

### Synthetic Strategy Comparison (`n=400`, seed=123)

| Strategy | Sim. Recovery % | Unnecessary Retries | Escalations | Guardrail Overrides | False-Action % |
|---|---|---|---|---|---|
| `fixed_retry` *(no caps)* | 30.50% | 278 | 0 | 0 | 69.50% |
| `rule_based` | 28.75% | 103 | 8 | 0 | 0.00% |
| `ml_assisted` | 26.25% | 21 | 0 | 0 | 0.00% |
| `ai_with_guardrails` | 24.25% *(auto)* | 31 | 17 | 36 (9.0%) | 0.00% |

Full analysis & assumptions: [docs/EVALUATION.md](docs/EVALUATION.md).

## 7. Documentation Index

- [ARCHITECTURE.md](ARCHITECTURE.md) | [SECURITY.md](SECURITY.md) | [docs/EVALUATION.md](docs/EVALUATION.md)
- [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) | [docs/INTERVIEW_PREPARATION.md](docs/INTERVIEW_PREPARATION.md)
- [docs/ADR/](docs/ADR/) | [CONTRIBUTING.md](CONTRIBUTING.md) | [CHANGELOG.md](CHANGELOG.md) | [LICENSE](LICENSE)

## 8. Known Limitations

- **Simulation only:** Payment retries, links, messages, and gateway settlement rows are synthetic.
- **No `shap` package installed:** Uses mathematically exact linear log-odds contributions from standardized `LogisticRegression` (see [ADR 002](docs/ADR/002-linear-attribution-vs-shap.md)).
- **Transitive npm audit notices:** Frontend Docker build reports upstream transitive advisories in Next.js/ESLint deps; tracked for upgrade rather than applying breaking `--force` bumps.
- **Single-process rate limiter & SQLite default:** Use Redis + PostgreSQL in multi-replica production deployments.
