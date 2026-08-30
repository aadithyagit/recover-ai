# RecoverAI Architecture

## System Overview

RecoverAI is an autonomous AI-powered payment recovery agent that detects revenue at risk, diagnoses failure causes, selects optimal recovery strategies, and executes bounded recovery workflows.

## Architecture Diagram

```mermaid
graph TD
    subgraph Frontend["Frontend (Next.js)"]
        UI[Dashboard UI]
        Pages[Pages: Dashboard, Payments, Audit, Escalations, Insights, Settings]
    end

    subgraph Backend["Backend (FastAPI)"]
        API[API Routes]
        
        subgraph Agent["Recovery Agent"]
            RE[Reasoning Engine]
            DE[Decision Engine]
            LLM[LLM - Gemini]
            DET[Deterministic Rules]
        end

        subgraph Tools["Tool Layer"]
            T1[get_payment_details]
            T2[get_customer_history]
            T3[classify_failure]
            T4[check_recovery_policy]
            T5[retry_payment]
            T6[generate_payment_link]
            T7[send_recovery_message]
            T8[schedule_retry]
            T9[escalate_case]
            T10[stop_recovery]
        end

        subgraph Safety["Policy / Guardrails"]
            G1[Retry Limit: 3]
            G2[Message Limit: 2]
            G3[Amount Threshold: ₹10,000]
            G4[Already Recovered Check]
            G5[Invalid Payment Check]
            G6[Repeated Failure Check]
        end

        subgraph Execution["Recovery Execution"]
            SIM[Payment Simulator]
            RZP[Razorpay Test API]
        end

        AL[Audit Logger]
        DB[(SQLite Database)]
    end

    UI --> API
    API --> Agent
    RE --> DE
    DE --> LLM
    DE --> DET
    Agent --> Tools
    Tools --> Safety
    Safety -->|"Allowed"| Execution
    Safety -->|"Blocked"| AL
    Execution --> SIM
    Execution -.->|"If configured"| RZP
    Execution --> AL
    AL --> DB
    API --> DB
```

## Why the LLM Cannot Bypass Financial Policies

The architecture enforces a strict separation between AI reasoning and financial action:

1. **The LLM only recommends actions** — it outputs a JSON decision with `action`, `reason`, `confidence`
2. **The Policy Layer validates every action** — deterministic guardrails check retry limits, amount thresholds, message limits
3. **The Tool Layer enforces rules** — each tool function independently validates permissions before executing
4. **Override mechanism** — if the LLM recommends an unsafe action (e.g., retry when limit reached), the guardrail layer overrides it to STOP or ESCALATE

This is implemented in `RecoveryAgent._enforce_guardrails()` which runs **after** every AI decision and **before** any action execution.

## Data Flow

```
1. Failed Payment Detected
   ↓
2. Payment Details Retrieved (get_payment_details)
   ↓
3. Failure Classified (classify_failure) — DETERMINISTIC
   ↓
4. Customer History Retrieved (get_customer_history)
   ↓
5. Recovery Policy Checked (check_recovery_policy) — DETERMINISTIC
   ↓
6. AI Decision Made (LLM or deterministic fallback)
   ↓
7. Guardrails Enforced — DETERMINISTIC, CANNOT BE BYPASSED
   ↓
8. Action Executed (retry/link/reminder/escalate/stop)
   ↓
9. Result Recorded in Audit Trail
   ↓
10. Metrics Updated
```

## Technology Stack

| Component | Technology |
|-----------|-----------|
| Frontend | Next.js, TypeScript, Tailwind CSS, Recharts, Lucide Icons |
| Backend | Python FastAPI, Uvicorn |
| Database | SQLite (SQLAlchemy ORM) |
| AI | Google Gemini (optional, with deterministic fallback) |
| Payment API | Razorpay Test Mode (optional, with simulation fallback) |

## Key Design Decisions

1. **Hybrid AI**: Use LLM for nuanced diagnosis, deterministic rules for policy enforcement
2. **SQLite**: Zero-config database for easy demo setup
3. **Graceful degradation**: App works without any API keys
4. **Audit-first**: Every action is logged before metrics are derived
5. **Simulation mode**: All recovery actions can be simulated for safe demos
