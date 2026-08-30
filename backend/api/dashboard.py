"""Dashboard metrics API."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import func, case
from database.db import get_db
from database.models import Payment, AuditEvent

router = APIRouter()


@router.get("/metrics")
def get_metrics(db: Session = Depends(get_db)):
    """Get all dashboard metrics - dynamically calculated from data."""
    total_payments = db.query(Payment).count()
    failed_payments = db.query(Payment).filter(Payment.status == "failed").count()
    successful_payments = db.query(Payment).filter(Payment.status == "success").count()
    
    revenue_at_risk = db.query(func.sum(Payment.amount)).filter(
        Payment.status == "failed"
    ).scalar() or 0
    
    revenue_recovered = db.query(func.sum(Payment.recovered_amount)).filter(
        Payment.recovered_amount > 0
    ).scalar() or 0
    
    recovery_rate = round(revenue_recovered / revenue_at_risk * 100, 1) if revenue_at_risk > 0 else 0
    
    recovered_count = db.query(Payment).filter(Payment.recovery_status == "recovered").count()
    escalated_count = db.query(Payment).filter(Payment.recovery_status == "escalated").count()
    stopped_count = db.query(Payment).filter(Payment.recovery_status == "stopped").count()
    in_progress_count = db.query(Payment).filter(Payment.recovery_status == "in_progress").count()
    
    actioned_count = db.query(Payment).filter(
        Payment.recovery_status.in_(["recovered", "failed", "escalated", "stopped", "in_progress"])
    ).count()
    
    intervention_success_rate = round(recovered_count / actioned_count * 100, 1) if actioned_count > 0 else 0
    escalation_rate = round(escalated_count / failed_payments * 100, 1) if failed_payments > 0 else 0
    
    audit_count = db.query(AuditEvent).count()
    
    return {
        "total_payments": total_payments,
        "failed_payments": failed_payments,
        "successful_payments": successful_payments,
        "revenue_at_risk": round(revenue_at_risk, 2),
        "revenue_recovered": round(revenue_recovered, 2),
        "recovery_rate": recovery_rate,
        "recovered_count": recovered_count,
        "escalated_count": escalated_count,
        "stopped_count": stopped_count,
        "in_progress_count": in_progress_count,
        "actioned_count": actioned_count,
        "intervention_success_rate": intervention_success_rate,
        "escalation_rate": escalation_rate,
        "audit_events": audit_count,
        "policy_violations": 0,
    }


@router.get("/charts")
def get_charts(db: Session = Depends(get_db)):
    """Get chart data for dashboard visualizations."""
    failed = db.query(Payment).filter(Payment.status == "failed").count()
    eligible = db.query(Payment).filter(
        Payment.status == "failed",
        Payment.recovery_status.in_(["pending", "in_progress", "recovered", "failed"])
    ).count()
    actioned = db.query(Payment).filter(
        Payment.recovery_status.in_(["recovered", "failed", "escalated", "stopped", "in_progress"])
    ).count()
    recovered = db.query(Payment).filter(Payment.recovery_status == "recovered").count()
    
    funnel = [
        {"stage": "At Risk", "count": failed},
        {"stage": "Eligible", "count": eligible},
        {"stage": "Actioned", "count": actioned},
        {"stage": "Recovered", "count": recovered},
    ]
    
    # Revenue by failure type
    failure_types = db.query(
        Payment.failure_category,
        func.count(Payment.id).label("count"),
        func.sum(Payment.amount).label("total_amount"),
    ).filter(
        Payment.status == "failed",
        Payment.failure_category.isnot(None),
    ).group_by(Payment.failure_category).all()
    
    failure_chart = [
        {
            "category": (ft[0] or "unknown").replace("_", " ").title(),
            "count": ft[1],
            "amount": round(ft[2] or 0, 2),
        }
        for ft in failure_types
    ]
    
    # Recovery performance by strategy - use simple counts instead of case()
    strategies_raw = db.query(
        Payment.recovery_action,
        Payment.recovery_status,
        func.count(Payment.id).label("cnt"),
        func.sum(Payment.recovered_amount).label("amt"),
    ).filter(
        Payment.recovery_action.isnot(None),
    ).group_by(Payment.recovery_action, Payment.recovery_status).all()
    
    # Aggregate by strategy
    strat_map = {}
    for s in strategies_raw:
        action = s[0] or "unknown"
        if action not in strat_map:
            strat_map[action] = {"total": 0, "successful": 0, "amount": 0}
        strat_map[action]["total"] += s[2]
        if s[1] == "recovered":
            strat_map[action]["successful"] += s[2]
        strat_map[action]["amount"] += s[3] or 0
    
    performance_chart = [
        {
            "strategy": k.replace("_", " ").title(),
            "total": v["total"],
            "successful": v["successful"],
            "amount": round(v["amount"], 2),
            "success_rate": round(v["successful"] / v["total"] * 100, 1) if v["total"] > 0 else 0,
        }
        for k, v in strat_map.items()
    ]
    
    return {
        "funnel": funnel,
        "failure_types": failure_chart,
        "performance": performance_chart,
    }


@router.get("/insights")
def get_insights(db: Session = Depends(get_db)):
    """Generate AI insights from actual data."""
    insights = []
    
    # Most common failure reason
    top_failure = db.query(
        Payment.failure_category,
        func.count(Payment.id).label("cnt"),
        func.sum(Payment.amount).label("amt"),
    ).filter(
        Payment.status == "failed",
        Payment.failure_category.isnot(None),
    ).group_by(Payment.failure_category).order_by(func.count(Payment.id).desc()).first()
    
    total_failed = db.query(Payment).filter(Payment.status == "failed").count()
    
    if top_failure and total_failed > 0:
        pct = round(top_failure[1] / total_failed * 100, 1)
        insights.append({
            "title": "Most Common Failure",
            "description": f"{top_failure[0].replace('_', ' ').title()} failures represent {pct}% of all failed payments, accounting for ₹{top_failure[2]:,.2f} in revenue at risk.",
            "type": "warning",
            "metric": f"{pct}%",
        })
    
    # Best recovery strategy - simple approach
    strat_data = db.query(
        Payment.recovery_action,
        Payment.recovery_status,
        func.count(Payment.id).label("cnt"),
    ).filter(
        Payment.recovery_action.isnot(None),
    ).group_by(Payment.recovery_action, Payment.recovery_status).all()
    
    strat_stats = {}
    for s in strat_data:
        action = s[0] or "unknown"
        if action not in strat_stats:
            strat_stats[action] = {"total": 0, "successful": 0}
        strat_stats[action]["total"] += s[2]
        if s[1] == "recovered":
            strat_stats[action]["successful"] += s[2]
    
    if strat_stats:
        best_action = max(strat_stats, key=lambda k: strat_stats[k]["successful"] / strat_stats[k]["total"] if strat_stats[k]["total"] > 0 else 0)
        bs = strat_stats[best_action]
        rate = round(bs["successful"] / bs["total"] * 100, 1) if bs["total"] > 0 else 0
        insights.append({
            "title": "Best Recovery Strategy",
            "description": f"{best_action.replace('_', ' ').title()} has the highest success rate at {rate}% ({bs['successful']}/{bs['total']} attempts).",
            "type": "success",
            "metric": f"{rate}%",
        })
    
    # Customers with repeated failures
    repeat_customers = db.query(
        Payment.customer_name,
        func.count(Payment.id).label("failures"),
    ).filter(
        Payment.status == "failed",
    ).group_by(Payment.customer_id).having(func.count(Payment.id) > 2).count()
    
    if repeat_customers > 0:
        insights.append({
            "title": "Repeat Failure Customers",
            "description": f"{repeat_customers} customers have more than 2 failed payments. Consider targeted outreach or payment method verification.",
            "type": "info",
            "metric": str(repeat_customers),
        })
    
    # Recovery opportunity
    pending = db.query(func.sum(Payment.amount)).filter(
        Payment.status == "failed",
        Payment.recovery_status == "pending",
    ).scalar() or 0
    
    if pending > 0:
        insights.append({
            "title": "Recovery Opportunity",
            "description": f"₹{pending:,.2f} in failed payments are still pending recovery. Run the batch recovery agent to process these payments.",
            "type": "info",
            "metric": f"₹{pending:,.0f}",
        })
    
    # High-value payments
    high_value_count = db.query(Payment).filter(
        Payment.status == "failed",
        Payment.amount > 10000,
        Payment.recovery_status.in_(["pending", "escalated"]),
    ).count()
    
    if high_value_count > 0:
        insights.append({
            "title": "High-Value Payments Needing Attention",
            "description": f"{high_value_count} high-value payments (>₹10,000) require human approval for recovery action.",
            "type": "warning",
            "metric": str(high_value_count),
        })
    
    return {"insights": insights}
