from __future__ import annotations

from collections import Counter
from datetime import datetime
from typing import Iterable, Optional

from .models import RiskStatus
from .repository import SQLiteRepository
from .risk import assess_risk


def run_monitoring(
    repository: SQLiteRepository,
    evaluated_at: datetime,
    *,
    triggered_by: str,
    trigger_type: str = "MANUAL",
    resident_ids: Optional[Iterable[str]] = None,
) -> dict:
    """Evaluate a resident scope once and persist a reproducible run summary."""

    selected_ids = sorted(
        set(resident_ids if resident_ids is not None else repository.list_resident_ids())
    )
    run = repository.start_monitoring_run(
        triggered_by=triggered_by,
        trigger_type=trigger_type,
        evaluated_at=evaluated_at,
    )
    counts: Counter[str] = Counter()
    incidents_created = 0

    try:
        for resident_id in selected_ids:
            assessment = assess_risk(
                repository.domain_events(resident_id),
                evaluated_at,
                away_until=repository.get_away_until(resident_id),
            )
            incident_id = None
            if assessment.status is RiskStatus.CHECKING_RESIDENT:
                existing = repository.get_open_incident(resident_id)
                incident = repository.create_or_get_open_incident(
                    resident_id, assessment, evaluated_at
                )
                incident_id = incident["incident_id"]
                if existing is None:
                    incidents_created += 1

            counts[assessment.status.value] += 1
            repository.add_monitoring_result(
                run["run_id"],
                resident_id,
                assessment.status.value,
                assessment.reason,
                incident_id,
                evaluated_at,
            )
    except Exception:
        repository.fail_monitoring_run(run["run_id"], evaluated_at)
        raise

    completed = repository.complete_monitoring_run(
        run["run_id"], evaluated_at, dict(counts), incidents_created
    )
    completed["results"] = repository.list_monitoring_results(run["run_id"])
    return completed
