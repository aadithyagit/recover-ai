"""Financial reconciliation API with CSV discrepancy report export."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from fastapi.responses import Response
from sqlalchemy.orm import Session

from database.db import get_db
from services.reconciliation import export_reconciliation_csv, reconcile_ledger, seed_synthetic_gateway_events
from services.security import resolve_merchant_id

router = APIRouter()


@router.get("")
def run_reconciliation(
    merchant_id: str = Depends(resolve_merchant_id),
    db: Session = Depends(get_db),
):
    seed_synthetic_gateway_events(db, merchant_id=merchant_id)
    return reconcile_ledger(db, merchant_id=merchant_id)


@router.get("/export")
def export_csv(
    merchant_id: str = Depends(resolve_merchant_id),
    db: Session = Depends(get_db),
):
    seed_synthetic_gateway_events(db, merchant_id=merchant_id)
    report = reconcile_ledger(db, merchant_id=merchant_id)
    csv_text = export_reconciliation_csv(report)
    return Response(
        content=csv_text,
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=recoverai_reconciliation.csv"},
    )
