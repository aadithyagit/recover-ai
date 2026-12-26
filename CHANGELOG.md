# Changelog

## [2.0.0] — 2026-12-26
### Added
- Razorpay test-mode webhook endpoint (`POST /api/webhooks/razorpay`) with HMAC-SHA256 verification, ±300s replay protection, event normalization, persistent idempotency, and out-of-order protection (`backend/services/webhook_service.py`).
- SHA-256 hash-chained audit logging (`backend/services/audit_chain.py`) + chain verification endpoint (`GET /api/audit/verify`).
- Explicit payment lifecycle state machine rejecting invalid transitions (`backend/services/state_machine.py`).
- DB-backed async recovery job queue with bounded retries, exponential backoff + jitter, DLQ, and idempotent tool execution locks (`backend/services/job_queue.py`).
- 8-scenario payment event replay & failure simulator (`backend/services/event_simulator.py`).
- Interpretable `scikit-learn` LogisticRegression recovery model with exact log-odds feature attributions (`backend/ml/recovery_model.py`) + 4-strategy reproducible benchmark (`backend/ml/strategy_benchmark.py`).
- Financial reconciliation module detecting 6 discrepancy types with CSV export (`backend/services/reconciliation.py`).
- Multi-merchant API key isolation, PII masking, rate limiting, and strict policy validation (`backend/services/security.py`, `backend/api/settings.py`).
- AI agent safety evaluation suite (`backend/tests/test_safety_eval.py`).
- Next.js `SIMULATION MODE` banner, real Audit Explorer wired to `/api/audit/verify`, and Reconciliation dashboard page.
- Full documentation suite (`ARCHITECTURE.md`, `SECURITY.md`, `CONTRIBUTING.md`, `CHANGELOG.md`, `LICENSE`, `docs/EVALUATION.md`, `docs/DEPLOYMENT.md`, `docs/ADR/`).

## [1.0.0] — 2026-11-21
- Initial public release built for Razorpay AI Builder Internship 2026 Track 3.
