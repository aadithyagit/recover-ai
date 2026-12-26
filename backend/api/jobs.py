"""Async recovery queue & dead-letter queue API."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from agents.recovery_agent import RecoveryAgent
from database.db import get_db
from database.models import Payment, RecoveryJob
from services.job_queue import enqueue_recovery_job, process_next_jobs
from services.security import resolve_merchant_id

router = APIRouter()


@router.post("/enqueue/{payment_id}")
def enqueue_job(
    payment_id: str,
    merchant_id: str = Depends(resolve_merchant_id),
    db: Session = Depends(get_db),
):
    job, created = enqueue_recovery_job(db, payment_id=payment_id, merchant_id=merchant_id)
    return {"created": created, "job_id": job.job_id, "status": job.status, "idempotency_key": job.idempotency_key}


@router.post("/enqueue-batch")
def enqueue_failed_batch(
    limit: int = Query(50, ge=1, le=500),
    merchant_id: str = Depends(resolve_merchant_id),
    db: Session = Depends(get_db),
):
    payments = (
        db.query(Payment)
        .filter(Payment.merchant_id == merchant_id, Payment.status == "failed", Payment.recovery_status == "pending")
        .limit(limit)
        .all()
    )
    created = 0
    for p in payments:
        _, was_new = enqueue_recovery_job(db, payment_id=p.id, merchant_id=merchant_id)
        if was_new:
            created += 1
    return {"enqueued": created, "candidates": len(payments)}


@router.post("/drain")
async def drain_queue(limit: int = Query(20, ge=1, le=100), db: Session = Depends(get_db)):
    agent = RecoveryAgent(db)

    def _run_sync(job: RecoveryJob):
        # Use deterministic strategy engine inside sync worker callback
        from agents.strategy_engine import recommend_with_explanation
        p = db.query(Payment).filter(Payment.id == job.payment_id).first()
        if not p:
            raise ValueError(f"Payment {job.payment_id} missing")
        return recommend_with_explanation(p, guardrails=agent.guardrails)

    return process_next_jobs(db, _run_sync, limit=limit, ignore_schedule=True)


@router.get("")
def list_jobs(status: str = Query(None), limit: int = Query(50, ge=1, le=200), db: Session = Depends(get_db)):
    q = db.query(RecoveryJob)
    if status:
        q = q.filter(RecoveryJob.status == status)
    jobs = q.order_by(RecoveryJob.id.desc()).limit(limit).all()
    return {
        "jobs": [
            {
                "job_id": j.job_id,
                "payment_id": j.payment_id,
                "merchant_id": j.merchant_id,
                "status": j.status,
                "attempts": j.attempts,
                "max_attempts": j.max_attempts,
                "last_error": j.last_error,
                "updated_at": j.updated_at.isoformat() if j.updated_at else None,
            }
            for j in jobs
        ]
    }
