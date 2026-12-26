# RecoverAI Architecture

```mermaid
flowchart TB
    subgraph Client["Frontend (Next.js 16 / React 19 / TypeScript)"]
        UI["Dashboard · Payments · Escalations · Audit · Reconciliation"]
    end

    subgraph Edge["FastAPI API Layer (backend/main.py)"]
        RL["Rate Limiting + Security Headers"]
        AUTH["Merchant Isolation (X-Merchant-API-Key)"]
        WH["Razorpay Webhook Endpoint (HMAC + Replay + Idempotency)"]
    end

    subgraph Engine["Decision, ML & Reliability Layer"]
        ML["LogisticRegression Scorer (exact log-odds attribution)"]
        STR["Strategy Engine + Prompt-Injection Guard"]
        GRD["Deterministic Guardrails (ALWAYS override AI)"]
        SM["Payment Lifecycle State Machine"]
        Q["Async Job Queue (backoff + jitter + DLQ + tool locks)"]
        REC["Financial Reconciliation Module"]
    end

    subgraph Store["Persistence & Audit"]
        DB["SQLite (SQLAlchemy) — Payments, Webhooks, Jobs, Policies, GatewayEvents"]
        AUD["SHA-256 Hash-Chained Audit Log + Verify Endpoint"]
    end

    UI --> RL --> AUTH
    WH --> SM --> AUD
    AUTH --> STR
    ML --> STR --> GRD --> SM
    GRD --> Q --> DB
    REC --> DB
    AUD --> DB
```

## Key Design Decisions
- **AI proposes, deterministic guardrails decide.** Unvalidated JSON, unknown tools, prompt injections in payment metadata, high-value amounts (>₹10,000), retry caps (≥3), message caps (≥2), and already-recovered payments are blocked deterministically.
- **Exactly-once illusions avoided.** At-least-once webhooks and retried jobs rely on persistent unique idempotency keys (`WebhookEvent.idempotency_key`, `RecoveryJob.idempotency_key`, `ToolExecutionLock.execution_key`) plus an explicit state machine.
- **Tamper-evident audit chain.** Every chained audit event hashes canonical JSON + `prev_hash` using SHA-256; `/api/audit/verify` recomputes the entire chain and pinpoints any modified or deleted record.
- **Honest ML attribution.** Exact additive log-odds contributions from standardized `LogisticRegression` (the mathematically exact linear counterpart to LinearSHAP) are exposed instead of faking SHAP calls.
