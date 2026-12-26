"""Database-backed async job queue with bounded retries, exponential backoff+jitter, DLQ, and idempotent tool execution."""

from __future__ import annotations

import random
import uuid
from datetime import datetime, timedelta
from typing import Callable, Optional

from sqlalchemy.orm import Session

from database.models import RecoveryJob, ToolExecutionLock
from services.audit_chain import append_chained_audit_event


def compute_backoff_seconds(attempt: int, base_seconds: float = 2.0, cap_seconds: float = 60.0, jitter_ratio: float = 0.25) -> float:
    """Exponential backoff with bounded jitter preventing retry storms."""
    exp = min(cap_seconds, base_seconds * (2 ** max(0, attempt - 1)))
    jitter = random.uniform(0.0, exp * jitter_ratio)
    return round(exp + jitter, 3)


def enqueue_recovery_job(
    db: Session,
    payment_id: str,
    merchant_id: str = "merch_demo",
    idempotency_key: Optional[str] = None,
    max_attempts: int = 3,
) -> tuple[RecoveryJob, bool]:
    """Enqueue a payment recovery job idempotently. Returns (job, created)."""
    key = idempotency_key or f"recover:{merchant_id}:{payment_id}"
    existing = db.query(RecoveryJob).filter(RecoveryJob.idempotency_key == key).first()
    if existing:
        return existing, False

    job = RecoveryJob(
        job_id=f"job_{uuid.uuid4().hex[:10]}",
        idempotency_key=key,
        merchant_id=merchant_id,
        payment_id=payment_id,
        status="queued",
        attempts=0,
        max_attempts=max_attempts,
        next_run_at=datetime.utcnow(),
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return job, True


def execute_tool_idempotently(
    db: Session,
    execution_key: str,
    payment_id: str,
    tool_name: str,
    fn: Callable[[], dict],
) -> tuple[dict, bool]:
    """Execute an agent tool at most once per execution_key (prevents double retries/charges)."""
    existing = db.query(ToolExecutionLock).filter(ToolExecutionLock.execution_key == execution_key).first()
    if existing:
        return dict(existing.outcome or {}), True

    result = fn()
    lock = ToolExecutionLock(
        execution_key=execution_key,
        payment_id=payment_id,
        tool_name=tool_name,
        outcome=result,
    )
    db.add(lock)
    db.commit()
    return result, False


def process_next_jobs(
    db: Session,
    handler: Callable[[RecoveryJob], dict],
    limit: int = 20,
    base_backoff: float = 2.0,
    ignore_schedule: bool = False,
) -> dict:
    """Process due queued/retry_wait jobs with bounded retries and dead-letter handling."""
    now = datetime.utcnow()
    query = db.query(RecoveryJob).filter(RecoveryJob.status.in_(["queued", "retry_wait"]))
    if not ignore_schedule:
        query = query.filter(RecoveryJob.next_run_at <= now)
    jobs = query.order_by(RecoveryJob.next_run_at.asc(), RecoveryJob.id.asc()).limit(limit).all()

    summary = {"processed": 0, "completed": 0, "retried": 0, "dead_lettered": 0, "details": []}
    for job in jobs:
        job.status = "processing"
        job.attempts += 1
        job.updated_at = datetime.utcnow()
        db.commit()

        try:
            outcome = handler(job)
            job.status = "completed"
            job.result_summary = outcome
            job.last_error = None
            job.updated_at = datetime.utcnow()
            db.commit()
            summary["completed"] += 1
            summary["details"].append({"job_id": job.job_id, "status": "completed", "attempts": job.attempts})
        except Exception as exc:
            job.last_error = str(exc)
            job.updated_at = datetime.utcnow()
            if job.attempts >= job.max_attempts:
                job.status = "dead_letter"
                summary["dead_lettered"] += 1
                append_chained_audit_event(
                    db=db,
                    payment_id=job.payment_id,
                    agent_action="JOB_DEAD_LETTERED",
                    reason=f"Job {job.job_id} exhausted {job.max_attempts} attempts: {exc}",
                    tool_called="job_queue",
                    result="dead_letter",
                    policy_check="bounded_retry_limit",
                    status="dead_letter",
                    merchant_id=job.merchant_id,
                    commit=False,
                )
            else:
                delay = compute_backoff_seconds(job.attempts, base_seconds=base_backoff)
                job.status = "retry_wait"
                job.next_run_at = datetime.utcnow() + timedelta(seconds=delay)
                summary["retried"] += 1
            db.commit()
            summary["details"].append({
                "job_id": job.job_id,
                "status": job.status,
                "attempts": job.attempts,
                "error": str(exc),
            })
        summary["processed"] += 1
    return summary
