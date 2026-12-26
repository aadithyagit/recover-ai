# Security Policy & Boundaries — RecoverAI

## Implemented Controls
- **Webhook Authentication:** Constant-time HMAC-SHA256 verification (`hmac.compare_digest`) via `X-Razorpay-Signature`.
- **Replay Protection:** Rejects webhook timestamps outside the ±300-second window (HTTP 409).
- **Idempotency & Out-of-Order Safety:** Unique `idempotency_key` deduplication in `webhook_events`; stale `payment.failed` events cannot revert already-recovered payments.
- **Tamper-Evident Audit Chain:** Append-only SHA-256 hash chaining verified via `GET /api/audit/verify`.
- **Prompt-Injection Defense & Schema Validation:** Strict allowlist (`SUPPORTED_ACTIONS`) and injection-pattern checks over untrusted payment metadata/LLM JSON responses.
- **Multi-Merchant Isolation:** SHA-256-hashed `X-Merchant-API-Key` scopes queries by `merchant_id`; cross-merchant spoofing returns HTTP 403.
- **PII Masking:** Email addresses and phone numbers are masked by default (`mask_pii=true`).
- **Rate Limiting & Security Headers:** Sliding-window middleware (`429`), `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`.
- **Safe Policy Bounds:** `PUT /api/settings/policy` rejects unsafe configurations removing `ESCALATE`/`STOP` or setting unbounded retry limits.

## Known Boundaries
- Simulation mode (`RECOVERAI_STRICT_AUTH=false`) defaults unauthenticated local calls to `merch_demo`. Set `RECOVERAI_STRICT_AUTH=true` and rotate `RAZORPAY_WEBHOOK_SECRET` before any non-local deployment.
- In-memory rate limiter resets on restart and is single-process only; use Redis or an API gateway in multi-replica deployments.
- No real customer PII, card PAN/CVV data, or real money ever touches this platform.
