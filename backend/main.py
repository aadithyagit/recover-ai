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
from api import payments, recovery, audit, dashboard, escalations, settings, guardrail_tests


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Create tables and seed data on startup."""
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_database(db)
    finally:
        db.close()
    yield


app = FastAPI(
    title="RecoverAI",
    description="Autonomous AI Payment Recovery Agent",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS for frontend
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
