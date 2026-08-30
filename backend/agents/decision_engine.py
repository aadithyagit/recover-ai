"""Hybrid decision engine: deterministic classification + optional LLM reasoning."""
import json
import os
import re
from typing import Optional
from tools.payment_tools import classify_failure


def deterministic_decision(payment, policy_result) -> dict:
    """Make a recovery decision using deterministic rules.
    Used as fallback when LLM is not available, or for obvious cases."""
    
    # If policy blocks, follow the policy
    if not policy_result.get("allowed", True):
        policy_name = policy_result.get("policy_name", "")
        if policy_name in ("already_recovered",):
            return {
                "action": "STOP",
                "reason": policy_result["reason"],
                "confidence": 1.0,
                "requires_human": False,
                "evidence": [policy_result["reason"]],
            }
        if policy_name in ("high_value_threshold", "invalid_payment"):
            return {
                "action": "ESCALATE",
                "reason": policy_result["reason"],
                "confidence": 1.0,
                "requires_human": True,
                "evidence": [policy_result["reason"]],
            }
        if policy_name in ("retry_limit", "repeated_failure"):
            return {
                "action": "STOP",
                "reason": policy_result["reason"],
                "confidence": 1.0,
                "requires_human": False,
                "evidence": [policy_result["reason"]],
            }
        if policy_name == "message_limit":
            return {
                "action": "STOP",
                "reason": policy_result["reason"],
                "confidence": 0.95,
                "requires_human": False,
                "evidence": [policy_result["reason"]],
            }
    
    # Classify failure
    failure_info = classify_failure(payment)
    failure_type = failure_info.get("type", "unknown")
    category = failure_info.get("failure_category", "unknown")
    recommended = failure_info.get("recommended_action", "ESCALATE")
    
    # Build evidence
    evidence = []
    attempt_count = getattr(payment, "attempt_count", 0) or 0
    amount = getattr(payment, "amount", 0) or 0
    success_rate = getattr(payment, "customer_success_rate", 0) or 0
    messages_sent = getattr(payment, "recovery_messages_sent", 0) or 0
    
    evidence.append(f"Failure category: {category}")
    evidence.append(f"Failure type: {failure_type}")
    evidence.append(f"Attempts: {attempt_count}/3")
    evidence.append(f"Customer success rate: {success_rate*100:.0f}%")
    evidence.append(f"Amount: ₹{amount:,.2f}")
    
    # Transient failures → retry
    if failure_type == "transient" and attempt_count < 3:
        confidence = 0.85 + (success_rate * 0.1)
        evidence.append("Transient failure detected - retry recommended")
        return {
            "action": "RETRY_PAYMENT",
            "reason": f"Transient {category} detected. Customer has {success_rate*100:.0f}% success rate. "
                      f"Attempt {attempt_count + 1}/3 is within retry limits.",
            "confidence": min(confidence, 0.98),
            "requires_human": False,
            "evidence": evidence,
        }
    
    # Customer-side failures
    if failure_type == "customer_side":
        if category == "insufficient_funds":
            if messages_sent < 2:
                evidence.append("Insufficient funds - reminder recommended")
                return {
                    "action": "SEND_REMINDER",
                    "reason": f"Customer has insufficient funds. Sending a recovery reminder "
                              f"({messages_sent + 1}/2 messages).",
                    "confidence": 0.78,
                    "requires_human": False,
                    "evidence": evidence,
                }
            else:
                evidence.append("Message limit reached")
                return {
                    "action": "STOP",
                    "reason": "Message limit reached. Cannot send more reminders.",
                    "confidence": 0.95,
                    "requires_human": False,
                    "evidence": evidence,
                }
        else:
            # Auth failure, etc. → payment link
            evidence.append(f"{category} - payment link recommended")
            return {
                "action": "GENERATE_PAYMENT_LINK",
                "reason": f"{category.replace('_', ' ').title()} detected. "
                          f"Generating a new payment link for the customer.",
                "confidence": 0.82,
                "requires_human": False,
                "evidence": evidence,
            }
    
    # Permanent/unknown failures
    if failure_type in ("permanent", "unknown"):
        if category == "payment_method_error":
            evidence.append("Payment method invalid - payment link with new method recommended")
            return {
                "action": "GENERATE_PAYMENT_LINK",
                "reason": "Payment method is invalid or expired. Customer needs to use an alternative payment method.",
                "confidence": 0.75,
                "requires_human": False,
                "evidence": evidence,
            }
        evidence.append("Unknown/permanent failure - escalation recommended")
        return {
            "action": "ESCALATE",
            "reason": f"Unknown or permanent failure type. Manual review required.",
            "confidence": 0.70,
            "requires_human": True,
            "evidence": evidence,
        }
    
    # Default fallback
    return {
        "action": "ESCALATE",
        "reason": "Unable to determine recovery action with sufficient confidence.",
        "confidence": 0.50,
        "requires_human": True,
        "evidence": evidence,
    }


async def llm_decision(payment_data: dict, customer_data: dict, failure_data: dict, policy_data: dict) -> Optional[dict]:
    """Use LLM for nuanced recovery reasoning. Returns None if LLM is unavailable."""
    api_key = os.getenv("GOOGLE_API_KEY", "")
    if not api_key:
        return None
    
    try:
        import google.generativeai as genai
        genai.configure(api_key=api_key)
        model = genai.GenerativeModel("gemini-2.0-flash")
        
        from agents.prompts import RECOVERY_AGENT_SYSTEM_PROMPT, build_analysis_prompt
        
        prompt = build_analysis_prompt(payment_data, customer_data, failure_data, policy_data)
        
        response = model.generate_content(
            [
                {"role": "user", "parts": [{"text": RECOVERY_AGENT_SYSTEM_PROMPT + "\n\n" + prompt}]},
            ],
            generation_config=genai.types.GenerationConfig(
                temperature=0.3,
                max_output_tokens=500,
            ),
        )
        
        text = response.text.strip()
        # Extract JSON from response
        json_match = re.search(r'\{[^{}]*\}', text, re.DOTALL)
        if json_match:
            result = json.loads(json_match.group())
            # Validate required fields
            if "action" in result and "reason" in result:
                result.setdefault("confidence", 0.8)
                result.setdefault("requires_human", False)
                result.setdefault("evidence", [])
                return result
    except Exception as e:
        print(f"LLM decision failed: {e}")
    
    return None
