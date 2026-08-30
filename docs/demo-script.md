# RecoverAI — 5-Minute Demo Script

## Prerequisites
- Application running (backend on :8000, frontend on :3000)
- Fresh database with seeded data

## Demo Flow

### 1. Dashboard Overview (60 seconds)
- Open http://localhost:3000
- Point out: 500 payments analyzed, ~85 failed, revenue at risk
- Show the "DEMO MODE" badge
- Explain: "This is RecoverAI — an autonomous AI agent that recovers failed payment revenue"

### 2. Run Recovery Agent (90 seconds)
- Click **"Run Recovery Agent"** button
- Watch the progress as it processes failed payments
- Point out the results: payments analyzed, eligible for recovery, actions executed, revenue recovered
- Show the recovery rate percentage
- Explain: "The agent analyzed every failed payment, classified the failure, checked policies, and selected the best recovery strategy"

### 3. Payment Detail (60 seconds)
- Navigate to **Payments** page
- Filter by "Recovered" status
- Click into a recovered payment
- Show:
  - AI Diagnosis explaining the failure
  - Recovery timeline showing step-by-step agent actions
  - Policy checks that were verified
- Explain: "Every decision is explainable with evidence and policy checks"

### 4. Guardrail Demo (60 seconds)
- Navigate to **Guardrails** page
- Click **"Run Tests"**
- Show all 5 tests passing:
  - ₹2,000 with 1 attempt → RETRY ✓
  - ₹2,000 with 3 attempts → STOP ✓
  - ₹20,000 → ESCALATE (human approval) ✓
  - Already successful → NO ACTION ✓
  - Invalid record → ESCALATE ✓
- Explain: "The AI can never bypass these safety rules"

### 5. Escalation Center (30 seconds)
- Navigate to **Escalations**
- Show high-value payments requiring human approval
- Approve or resolve one
- Explain: "High-value payments are always escalated to humans"

### 6. Audit Trail (30 seconds)
- Navigate to **Audit**
- Show the chronological log of every agent action
- Explain: "Complete audit trail for compliance and transparency"

### 7. Key Points to Highlight
- AI agent makes real decisions (not just if/else)
- All financial policies are deterministic and cannot be bypassed
- Works without any API keys (graceful demo mode)
- Metrics are calculated from actual data, not hard-coded
- Complete audit trail for every action
