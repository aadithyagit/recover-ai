"""Razorpay API abstraction layer. Uses test mode API if credentials are available, falls back to simulation."""
import os
import httpx
import base64
from typing import Optional


class RazorpayService:
    """Abstraction over Razorpay API. Works in demo mode without credentials."""

    def __init__(self):
        self.key_id = os.getenv("RAZORPAY_KEY_ID", "")
        self.key_secret = os.getenv("RAZORPAY_KEY_SECRET", "")
        self.base_url = "https://api.razorpay.com/v1"
        self.is_configured = bool(self.key_id and self.key_secret)

    def _auth_header(self):
        if not self.is_configured:
            return {}
        credentials = base64.b64encode(f"{self.key_id}:{self.key_secret}".encode()).decode()
        return {"Authorization": f"Basic {credentials}"}

    async def create_payment_link(self, amount: float, customer_name: str, description: str = "") -> Optional[dict]:
        """Create a Razorpay payment link in test mode."""
        if not self.is_configured:
            return None  # Fall back to simulation

        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    f"{self.base_url}/payment_links",
                    headers=self._auth_header(),
                    json={
                        "amount": int(amount * 100),  # Razorpay uses paise
                        "currency": "INR",
                        "description": description or f"Recovery payment for {customer_name}",
                        "customer": {"name": customer_name},
                        "notify": {"sms": False, "email": False},
                        "reminder_enable": False,
                    },
                )
                if response.status_code == 200:
                    data = response.json()
                    return {
                        "id": data.get("id"),
                        "short_url": data.get("short_url"),
                        "amount": amount,
                        "status": data.get("status"),
                    }
        except Exception:
            pass
        return None

    async def fetch_payment(self, payment_id: str) -> Optional[dict]:
        """Fetch payment details from Razorpay."""
        if not self.is_configured:
            return None
        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(
                    f"{self.base_url}/payments/{payment_id}",
                    headers=self._auth_header(),
                )
                if response.status_code == 200:
                    return response.json()
        except Exception:
            pass
        return None
