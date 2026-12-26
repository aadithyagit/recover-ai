"""FastAPI application entry point."""
import os
import sys

# Add backend to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from dotenv import load_dotenv
load_dotenv()

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from database.db import Base, engine, SessionLocal
from database.seed import seed_database
from api import payments, recovery, audit, dashboard, escalations, settings, guardrail_tests, webhooks, jobs, simulator, reconciliation
from services.security import RateLimitMiddleware
from services.reconciliation import seed_synthetic_gateway_events


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Create tables and seed synthetic demo data on startup."""
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_database(db)
        seed_synthetic_gateway_events(db)
    finally:
        db.close()
    yield


app = FastAPI(
    title="RecoverAI",
    description=(
        "AI-Assisted Payment Recovery Platform (Simulation Mode) with HMAC webhooks, "
        "idempotency, SHA-256 hash-chained audit logs, interpretable ML recovery scoring, "
        "async retry/DLQ queues, reconciliation, and deterministic safety guardrails."
    ),
    version="2.0.0",
    lifespan=lifespan,
)

# Rate limiting + security headers + CORS for local frontend
app.add_middleware(RateLimitMiddleware, max_requests=180, window_seconds=60)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register routers
app.include_router(dashboard.router, prefix="/api/dashboard", tags=["Dashboard"])
app.include_router(payments.router, prefix="/api/payments", tags=["Payments"])
app.include_router(recovery.router, prefix="/api/recovery", tags=["Recovery"])
app.include_router(audit.router, prefix="/api/audit", tags=["Audit"])
app.include_router(escalations.router, prefix="/api/escalations", tags=["Escalations"])
app.include_router(settings.router, prefix="/api/settings", tags=["Settings"])
app.include_router(guardrail_tests.router, prefix="/api/guardrails", tags=["Guardrails"])
app.include_router(webhooks.router, prefix="/api/webhooks", tags=["Webhooks"])
app.include_router(jobs.router, prefix="/api/jobs", tags=["Async Queue"])
app.include_router(simulator.router, prefix="/api/simulator", tags=["Simulator & ML Eval"])
app.include_router(reconciliation.router, prefix="/api/reconciliation", tags=["Reconciliation"])


@app.get("/api/health")
@app.get("/health")
async def health():
    return {"status": "healthy", "service": "RecoverAI", "demo_mode": True}


@app.get("/ready")
async def readiness_check():
    """Readiness probe checking database connectivity."""
    try:
        db = SessionLocal()
        db.execute(text("SELECT 1"))
        db.close()
        return {"status": "ready", "database": "connected"}
    except Exception as e:
        return {"status": "degraded", "database": str(e)}
