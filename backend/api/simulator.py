"""Chaos & event replay simulator API plus ML evaluation endpoint."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from database.db import get_db
from ml.strategy_benchmark import run_strategy_comparison
from services.event_simulator import AVAILABLE_SCENARIOS, run_replay_scenario

router = APIRouter()


@router.get("/scenarios")
def list_scenarios():
    return {"scenarios": AVAILABLE_SCENARIOS}


@router.post("/replay/{scenario_name}")
def replay(
    scenario_name: str,
    payment_id: str = Query(None),
    db: Session = Depends(get_db),
):
    try:
        return run_replay_scenario(db, scenario_name, payment_id=payment_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.get("/strategy-comparison")
def strategy_comparison():
    return run_strategy_comparison()
