"""Payment simulation service for demo mode."""
import random
from datetime import datetime
import string


class PaymentSimulator:
    """Simulates payment recovery outcomes using configurable probabilities."""

    def __init__(
        self,
        retry_success_prob=0.65,
        payment_link_success_prob=0.55,
        reminder_success_prob=0.35,
    ):
        self.retry_success_prob = retry_success_prob
        self.payment_link_success_prob = payment_link_success_prob
        self.reminder_success_prob = reminder_success_prob

    def simulate_retry(self, payment) -> dict:
        """Simulate a payment retry attempt."""
        success = random.random() < self.retry_success_prob
        return {
            "success": success,
            "status": "success" if success else "failed",
            "message": "Payment retry successful" if success else "Payment retry failed - bank declined",
            "timestamp": datetime.utcnow().isoformat(),
            "recovered_amount": payment.amount if success else 0,
            "simulation": True,
        }

    def simulate_payment_link(self, payment) -> dict:
        """Simulate generating and customer using a payment link."""
        link_id = "".join(random.choices(string.ascii_uppercase + string.digits, k=8))
        success = random.random() < self.payment_link_success_prob
        return {
            "success": success,
            "payment_link": f"https://rzp.io/demo/{link_id}",
            "status": "success" if success else "pending",
            "message": "Customer completed payment via link" if success else "Payment link generated - awaiting customer action",
            "timestamp": datetime.utcnow().isoformat(),
            "recovered_amount": payment.amount if success else 0,
            "simulation": True,
        }

    def simulate_reminder(self, payment, channel="email") -> dict:
        """Simulate sending a recovery reminder message."""
        success = random.random() < self.reminder_success_prob
        customer_name = payment.customer_name.split()[0] if payment.customer_name else "Customer"

        templates = {
            "email": {
                "subject": f"Complete your payment of ₹{payment.amount:,.2f}",
                "body": f"Hi {customer_name}, your recent payment of ₹{payment.amount:,.2f} could not be completed. "
                        f"Please retry using the secure link below.",
                "preview": f"📧 Email sent to {payment.customer_email or 'customer@email.com'}",
            },
            "sms": {
                "body": f"Hi {customer_name}, your payment of ₹{payment.amount:,.2f} failed. "
                        f"Retry securely: https://rzp.io/demo/{''.join(random.choices(string.ascii_uppercase, k=6))}",
                "preview": f"📱 SMS sent to {payment.customer_phone or '+91XXXXXXXXXX'}",
            },
            "whatsapp": {
                "body": f"Hi {customer_name} 👋\n\nYour recent payment of ₹{payment.amount:,.2f} could not be completed.\n\n"
                        f"You can retry securely using this link:\nhttps://rzp.io/demo/{''.join(random.choices(string.ascii_uppercase, k=6))}\n\n"
                        f"If you need help, reply to this message.",
                "preview": f"💬 WhatsApp sent to {payment.customer_phone or '+91XXXXXXXXXX'}",
            },
        }

        template = templates.get(channel, templates["email"])

        return {
            "success": success,
            "channel": channel,
            "message_preview": template,
            "status": "success" if success else "sent",
            "message": f"Recovery {channel} {'converted' if success else 'sent'} to {customer_name}",
            "timestamp": datetime.utcnow().isoformat(),
            "recovered_amount": payment.amount if success else 0,
            "simulation": True,
        }

    def simulate_scheduled_retry(self, payment) -> dict:
        """Simulate scheduling a retry for later."""
        return {
            "success": True,
            "status": "scheduled",
            "message": f"Retry scheduled for payment {payment.id}",
            "scheduled_at": datetime.utcnow().isoformat(),
            "recovered_amount": 0,
            "simulation": True,
        }
