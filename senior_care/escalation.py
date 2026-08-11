from __future__ import annotations

from datetime import datetime, timedelta
from typing import Iterable, Optional

from .repository import SQLiteRepository


ESCALATION_MESSAGE = (
    "생활 신호와 AI 스피커 응답이 확인되지 않았습니다. 안전 확인이 필요합니다."
)


def start_escalation(
    repository: SQLiteRepository,
    incident_id: str,
    sent_at: datetime,
    *,
    policy_id: str = "default",
) -> dict:
    existing = repository.list_escalation_attempts(incident_id)
    if existing:
        return existing[-1]
    policy = repository.get_escalation_policy(policy_id)
    if policy is None or not policy["contacts"]:
        raise ValueError("escalation policy has no contacts")
    contact = policy["contacts"][0]
    acknowledge_by = sent_at + timedelta(
        minutes=policy["acknowledge_timeout_minutes"]
    )
    return repository.create_escalation_attempt(
        incident_id,
        policy_id,
        contact["step_order"],
        contact["recipient_type"],
        contact["channel"],
        sent_at,
        acknowledge_by,
        ESCALATION_MESSAGE,
    )


def process_overdue_escalations(
    repository: SQLiteRepository,
    at: datetime,
    *,
    resident_ids: Optional[Iterable[str]] = None,
) -> dict:
    scope = list(resident_ids) if resident_ids is not None else None
    overdue = repository.list_overdue_escalation_attempts(at, scope)
    expired = []
    created = []

    for attempt in overdue:
        repository.expire_escalation_attempt(attempt["attempt_id"])
        expired.append(attempt["attempt_id"])
        policy = repository.get_escalation_policy(attempt["policy_id"])
        contacts = policy["contacts"] if policy else []
        next_contact = next(
            (
                contact
                for contact in contacts
                if contact["step_order"] > attempt["step_order"]
            ),
            None,
        )
        if next_contact is None:
            continue
        acknowledge_by = at + timedelta(
            minutes=policy["acknowledge_timeout_minutes"]
        )
        created.append(
            repository.create_escalation_attempt(
                attempt["incident_id"],
                attempt["policy_id"],
                next_contact["step_order"],
                next_contact["recipient_type"],
                next_contact["channel"],
                at,
                acknowledge_by,
                ESCALATION_MESSAGE,
            )
        )

    return {
        "processed_at": at.isoformat(),
        "expired_attempt_ids": expired,
        "created_attempts": created,
        "expired_count": len(expired),
        "created_count": len(created),
    }
