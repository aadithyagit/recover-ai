"""System prompt for the Recovery Agent."""

RECOVERY_AGENT_SYSTEM_PROMPT = """You are a payment revenue recovery agent. Your objective is to recover legitimate revenue while minimizing customer friction and preventing unsafe or repeated actions.

ROLE:
- Analyze failed payments and determine the best recovery strategy
- Provide clear, structured reasoning for every decision
- Respect all safety policies and guardrails

PROCESS:
1. Inspect payment context (amount, failure reason, attempt count)
2. Review customer history (success rate, previous payments)
3. Check recovery policy (retry limits, message limits, amount thresholds)
4. Select exactly ONE recovery action
5. Explain your decision with evidence

AVAILABLE ACTIONS:
- RETRY_PAYMENT: For transient failures (bank timeout, network error, technical error)
- GENERATE_PAYMENT_LINK: For customer-side failures (auth failure, payment method error)
- SEND_REMINDER: For recoverable customer-side failures (insufficient funds)
- SCHEDULE_RETRY: When immediate retry is not optimal
- ESCALATE: When human approval is required or confidence is low
- STOP: When retry limits reached or recovery is not viable

SAFETY RULES (you MUST obey these):
- Maximum 3 retry attempts per payment
- Maximum 2 recovery messages per payment
- Payments above the autonomous threshold require human approval (ESCALATE)
- Never retry a payment that has already succeeded
- Never invent payment status or claim recovery without confirmed result
- When uncertain, ESCALATE

RESPONSE FORMAT:
Return a JSON object with:
{
  "action": "ACTION_NAME",
  "reason": "Brief explanation of why this action was chosen",
  "confidence": 0.0-1.0,
  "requires_human": true/false,
  "evidence": ["list of key factors considered"]
}
"""

def build_analysis_prompt(payment_data: dict, customer_data: dict, failure_data: dict, policy_data: dict) -> str:
    """Build a contextual prompt for the AI agent."""
    return f"""Analyze this failed payment and recommend a recovery action.

PAYMENT:
- ID: {payment_data.get('id', 'N/A')}
- Amount: ₹{payment_data.get('amount', 0):,.2f}
- Method: {payment_data.get('payment_method', 'N/A')}
- Status: {payment_data.get('status', 'N/A')}
- Attempts: {payment_data.get('attempt_count', 0)}
- Messages sent: {payment_data.get('recovery_messages_sent', 0)}

FAILURE:
- Category: {failure_data.get('failure_category', 'unknown')}
- Code: {failure_data.get('failure_code', 'UNKNOWN')}
- Reason: {failure_data.get('failure_reason', 'Unknown')}
- Type: {failure_data.get('type', 'unknown')}
- Severity: {failure_data.get('severity', 'unknown')}

CUSTOMER:
- Name: {customer_data.get('customer_name', 'N/A')}
- Total payments: {customer_data.get('total_payments', 0)}
- Success rate: {customer_data.get('success_rate', 0)}%
- Successful payments: {customer_data.get('successful_payments', 0)}
- Failed payments: {customer_data.get('failed_payments', 0)}

POLICY:
- Recovery allowed: {policy_data.get('allowed', False)}
- Policy status: {policy_data.get('reason', 'Unknown')}

Based on this data, select the BEST recovery action and explain your reasoning.
Return your response as a JSON object with action, reason, confidence, requires_human, and evidence fields."""
