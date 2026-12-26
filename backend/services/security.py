"""Security helpers: HMAC-SHA256 webhook verification, PII masking, rate limiting, and merchant isolation."""

from __future__ import annotations

import hashlib
import hmac
import os
import time
from collections import defaultdict, deque
from typing import Deque, Dict, Optional

from fastapi import Depends, Header, HTTPException, Request
from sqlalchemy.orm import Session
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from database.db import get_db
from database.models import MerchantPolicy


def get_webhook_secret() -> str:
    return os.getenv("RAZORPAY_WEBHOOK_SECRET", "recoverai-test-webhook-secret-change-in-prod")


def compute_hmac_signature(raw_body: bytes, secret: Optional[str] = None) -> str:
    """Compute hex HMAC-SHA256 signature matching Razorpay webhook verification."""
    key = (secret if secret is not None else get_webhook_secret()).encode("utf-8")
    return hmac.new(key, raw_body, hashlib.sha256).hexdigest()


def verify_hmac_signature(raw_body: bytes, signature: str, secret: Optional[str] = None) -> bool:
    """Verify Razorpay HMAC-SHA256 webhook signature in constant time."""
    if not signature:
        return False
    expected = compute_hmac_signature(raw_body, secret=secret)
    return hmac.compare_digest(expected, signature.strip().lower())


def hash_api_key(api_key: str) -> str:
    return hashlib.sha256(api_key.encode("utf-8")).hexdigest()


def mask_email(email: Optional[str]) -> Optional[str]:
    if not email or "@" not in email:
        return None
    local, domain = email.split("@", 1)
    if len(local) <= 2:
        return f"***@{domain}"
    return f"{local[0]}***{local[-1]}@{domain}"


def mask_phone(phone: Optional[str]) -> Optional[str]:
    if not phone or len(phone) < 4:
        return None
    return "*" * max(0, len(phone) - 4) + phone[-4:]


def resolve_merchant_id(
    x_merchant_id: Optional[str] = Header(None),
    x_merchant_api_key: Optional[str] = Header(None),
    db: Session = Depends(get_db),
) -> str:
    """Resolve and isolate merchant context.

    When X-Merchant-API-Key is provided, authenticate strictly against MerchantPolicy.api_key_hash.
    When X-Merchant-ID is provided without key in non-demo strict mode, reject with 401.
    In local demo mode, omitted credentials safely scope to 'merch_demo'.
    """
    strict_auth = os.getenv("RECOVERAI_STRICT_AUTH", "false").lower() in {"1", "true", "yes"}

    if x_merchant_api_key:
        key_hash = hash_api_key(x_merchant_api_key.strip())
        merchant = db.query(MerchantPolicy).filter(MerchantPolicy.api_key_hash == key_hash).first()
        if not merchant:
            raise HTTPException(status_code=401, detail="Invalid merchant API key.")
        if x_merchant_id and x_merchant_id.strip() != merchant.merchant_id:
            raise HTTPException(status_code=403, detail="Cross-merchant access denied.")
        return merchant.merchant_id

    if strict_auth:
        raise HTTPException(status_code=401, detail="X-Merchant-API-Key header required.")

    if x_merchant_id and x_merchant_id.strip():
        return x_merchant_id.strip()
    return "merch_demo"


class RateLimitMiddleware(BaseHTTPMiddleware):
    """In-memory sliding-window rate limiter protecting API endpoints from burst abuse."""

    def __init__(self, app, max_requests: int = 120, window_seconds: int = 60):
        super().__init__(app)
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: Dict[str, Deque[float]] = defaultdict(deque)

    async def dispatch(self, request: Request, call_next):
        if request.url.path in {"/health", "/ready", "/api/health"}:
            return await call_next(request)
        client_ip = request.client.host if request.client else "unknown"
        now = time.time()
        bucket = self._hits[client_ip]
        while bucket and now - bucket[0] > self.window_seconds:
            bucket.popleft()
        if len(bucket) >= self.max_requests:
            return JSONResponse(
                status_code=429,
                content={"error": "Rate limit exceeded. Retry shortly."},
            )
        bucket.append(now)
        response = await call_next(request)
        response.headers["X-RateLimit-Limit"] = str(self.max_requests)
        response.headers["X-RateLimit-Remaining"] = str(max(0, self.max_requests - len(bucket)))
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        return response
