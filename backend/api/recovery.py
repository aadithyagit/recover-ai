"""Recovery execution API."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from database.db import get_db
from agents.recovery_agent import RecoveryAgent

router = APIRouter()


@router.post("/batch")
async def run_batch_recovery(db: Session = Depends(get_db)):
    """Run recovery agent on all pending failed payments."""
    agent = RecoveryAgent(db)
    results = await agent.process_batch()
    return results


@router.post("/demo")
async def run_demo(db: Session = Depends(get_db)):
    """Run curated demo scenario."""
    agent = RecoveryAgent(db)
    results = await agent.run_demo_scenario()
    return results


@router.post("/single/{payment_id}")
async def recover_single(payment_id: str, db: Session = Depends(get_db)):
    """Run recovery agent on a single payment."""
    agent = RecoveryAgent(db)
    result = await agent.process_payment(payment_id)
    return result
