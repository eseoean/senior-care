from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any, Dict, List

from .repository import SQLiteRepository


def build_operational_summary(
    repository: SQLiteRepository,
    resident_ids: List[str],
    days: int,
    evaluated_at: datetime,
    scope_label: str,
) -> Dict[str, Any]:
    period_end = evaluated_at.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)
    period_start = period_end - timedelta(days=days)
    metrics = repository.get_operational_metrics(
        resident_ids, period_start, period_end
    )

    incident_count = metrics["incidents_created"]
    escalation_count = metrics["incidents_with_escalation"]
    event_counts = {item["date"]: item["count"] for item in metrics["daily_events"]}
    incident_counts = {
        item["date"]: item["count"] for item in metrics["daily_incidents"]
    }
    trend = []
    current = period_start
    while current < period_end:
        date = current.date().isoformat()
        trend.append(
            {
                "date": date,
                "events_received": event_counts.get(date, 0),
                "incidents_created": incident_counts.get(date, 0),
            }
        )
        current += timedelta(days=1)

    return {
        "period_start": period_start,
        "period_end": period_end,
        "days": days,
        "scope_label": scope_label,
        "residents_monitored": metrics["residents_monitored"],
        "events_received": metrics["events_received"],
        "incidents_created": incident_count,
        "resolved_safe": metrics["resolved_safe"],
        "unresolved_incidents": metrics["unresolved_incidents"],
        "safety_resolution_rate": _rate(metrics["resolved_safe"], incident_count),
        "auto_check_success_rate": _rate(metrics["auto_resolved"], incident_count),
        "average_ack_minutes": (
            round(metrics["average_ack_minutes"], 1)
            if metrics["average_ack_minutes"] is not None
            else None
        ),
        "escalation_handoff_rate": _rate(
            metrics["incidents_with_handoff"], escalation_count
        ),
        "consent_collection_stopped": metrics["consent_collection_stopped"],
        "trend": trend,
        "evaluated_at": evaluated_at,
    }


def _rate(numerator: int, denominator: int) -> float:
    if denominator == 0:
        return 0.0
    return round(numerator / denominator * 100, 1)
