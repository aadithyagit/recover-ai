# ADR 001: Deterministic Guardrails Always Override AI Recommendations

- **Status:** Accepted
- **Date:** 2026-12-26

## Context
Unconstrained LLM agents in payment flows can hallucinate invalid tools, exceed retry/contact limits, retry already-settled payments, or fall victim to prompt injection inside customer/gateway metadata.

## Decision
Isolate AI/LLM output behind strict JSON schema validation, an explicit action allowlist, prompt-injection detection, and hard-coded deterministic policy checks (`RecoveryGuardrails` + `strategy_engine.py`) that unconditionally override AI decisions before tool execution.

## Consequences
- Safety invariants hold even when an LLM returns malformed JSON, malicious instructions, or overconfident bad actions.
- Adds minimal local overhead (`<1 ms`) and produces transparent `guardrail_override` audit records.
