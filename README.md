# RecoverAI — Autonomous AI Payment Recovery Agent

> An AI-powered system that detects failed payments, diagnoses failure causes, and autonomously recovers revenue using bounded, policy-safe interventions.

Built for the **Razorpay AI Builder Internship 2026** — Track 3: AI Revenue Recovery

---

## 🎯 Problem

Payment failures silently erode merchant revenue. Failed transactions from bank timeouts, insufficient funds, expired cards, and authentication drops often go unaddressed. Merchants lose revenue that could be recovered with timely, appropriate intervention.

## 💡 Solution

RecoverAI is an autonomous AI agent that closes the recovery loop:

**Detect → Diagnose → Decide → Act → Verify → Measure**

The agent analyzes every failed payment, classifies the failure type, considers customer history and recovery policies, selects the optimal intervention strategy, executes bounded recovery actions, and measures recovered revenue — all with complete auditability.

---

## ✨ Features

| Feature | Description |
|---------|------------|
| **AI Recovery Agent** | Hybrid deterministic + LLM agent that reasons about each payment |
| **10 Agent Tools** | Controlled functions for payment retrieval, retry, link generation, messaging, escalation |
| **Deterministic Guardrails** | Hard-coded retry limits, amount thresholds, message caps that AI cannot bypass |
| **Batch Processing** | Process all failed payments with one click |
| **Recovery Dashboard** | Real-time metrics, charts, and funnel visualization |
| **Audit Trail** | Complete log of every agent decision and action |
| **Human Escalation** | High-value payments automatically escalated for approval |
| **AI Insights** | Data-driven recommendations from actual recovery patterns |
| **Guardrail Tests** | 5 test scenarios demonstrating safety rule enforcement |
| **Demo Mode** | Full simulation without requiring API keys or real money |
| **Razorpay Integration** | Optional test-mode API integration |

---

## 🏗 Architecture

```
User → Dashboard → Recovery Agent → Reasoning Layer → Tool Layer → Policy Guardrails → Recovery Execution → Audit Log → Metrics
```

See [docs/architecture.md](docs/architecture.md) for the full architecture diagram.

### Key Safety Design

The LLM **cannot** bypass financial policies:
1. LLM recommends an action (JSON with action, reason, confidence)
2. Deterministic guardrails validate the recommendation
3. If policy is violated, the guardrail **overrides** the LLM decision
4. Each tool independently enforces its own safety checks

---

## 🛠 Tech Stack

| Layer | Technology |
|-------|-----------|
| Frontend | Next.js, TypeScript, Tailwind CSS, Recharts, Lucide Icons |
| Backend | Python FastAPI, Uvicorn |
| Database | SQLite (SQLAlchemy) |
| AI | Google Gemini (with deterministic fallback) |
| Payments | Razorpay Test API (with simulation fallback) |

---

## 🤖 AI Agent

### Tools
- `get_payment_details()` — Retrieve payment information
- `get_customer_history()` — Analyze customer payment patterns
- `classify_failure()` — Deterministic failure classification
- `check_recovery_policy()` — Verify all safety policies
- `retry_payment()` — Execute a guarded payment retry
- `generate_payment_link()` — Create a recovery payment link
- `send_recovery_message()` — Send email/SMS/WhatsApp reminder
- `schedule_retry()` — Schedule a deferred retry
- `escalate_case()` — Escalate to human review
- `stop_recovery()` — Stop recovery when limits are reached

### Decision Flow
1. Classify failure (deterministic)
2. Retrieve customer history
3. Check all recovery policies
4. AI reasoning (LLM or deterministic fallback)
5. Guardrail enforcement (deterministic override)
6. Execute action via controlled tool
7. Log to audit trail

---

## 🛡 Guardrails

| Rule | Limit | Action |
|------|-------|--------|
| Retry attempts | Max 3 | STOP |
| Recovery messages | Max 2 per payment | STOP sending |
| High-value payments | Above ₹10,000 | ESCALATE to human |
| Repeated failures | 3+ consecutive | STOP |
| Already recovered | Status = success | NO ACTION |
| Invalid data | Missing/inconsistent | ESCALATE |

---

## 📊 Metrics

All metrics are **dynamically calculated** from actual data:

- **Revenue at Risk** = Sum of failed payment amounts
- **Revenue Recovered** = Sum of successfully recovered amounts
- **Recovery Rate** = Recovered / At Risk × 100
- **Intervention Success Rate** = Successful / Total Actions × 100
- **Escalation Rate** = Escalated / At Risk × 100

---

## 🚀 Quick Start

### Prerequisites
- Python 3.11+
- Node.js 18+
- npm

### Setup

```bash
# Clone and navigate
cd recover-ai

# Backend setup
cd backend
pip install -r requirements.txt
cd ..

# Frontend setup
cd frontend
npm install
cd ..

# Copy environment template
copy .env.example .env
```

### Run

**With Docker Compose:**
```bash
docker compose up --build
```
- Frontend: http://localhost:3000
- Backend API & Docs: http://localhost:8000/docs
- Health Check: http://localhost:8000/health

**Windows Batch:**
```bash
start.bat
```

**Manual:**
```bash
# Terminal 1: Backend
cd backend
python -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload

# Terminal 2: Frontend
cd frontend
npm run dev
```

### Running Tests

```bash
cd backend
pytest tests/ -v
```

Open http://localhost:3000

### Environment Variables

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `GOOGLE_API_KEY` | No | — | Gemini API key for LLM reasoning |
| `RAZORPAY_KEY_ID` | No | — | Razorpay test mode key |
| `RAZORPAY_KEY_SECRET` | No | — | Razorpay test mode secret |
| `DATABASE_URL` | No | `sqlite:///./recoverai.db` | Database connection |

The application works **without any API keys** using deterministic fallback and simulation mode.

---

## 🧪 Testing

```bash
cd backend
python -m pytest tests/test_all.py -v
```

**20 automated tests** covering:
- Retry limit enforcement
- High-value payment escalation
- Message limit enforcement
- Already-recovered protection
- Invalid payment detection
- Decision engine logic
- Failure classification
- Metric calculations

---

## 📸 Demo

1. Dashboard loads with 500 pre-seeded payments
2. Click "Run Recovery Agent" to process all failed payments
3. View recovery results on dashboard
4. Click into individual payments to see AI diagnosis
5. Run guardrail tests to verify safety rules
6. Check audit trail for complete action history

See [docs/demo-script.md](docs/demo-script.md) for the full 5-minute demo script.

---

## ⚠️ Limitations

- Recovery actions are simulated (no real money moves in demo mode)
- LLM integration requires a Google Gemini API key (falls back to deterministic rules)
- Razorpay integration requires test mode credentials (falls back to simulation)
- Single-threaded batch processing (production would use async workers)
- No real notification delivery (messages are previewed only)

## 🔮 Future Work

- Real notification providers (Twilio, SendGrid, WhatsApp Business API)
- Predictive recovery scoring using ML models
- Real-time Razorpay webhook integration
- Merchant-specific recovery policy configuration
- Multi-currency support
- Advanced analytics with cohort analysis
- A/B testing for recovery strategies

---

## 📝 License

Built for the Razorpay AI Builder Internship 2026 submission.
