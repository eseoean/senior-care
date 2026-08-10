from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Iterable

from .models import Event, EventType, RiskAssessment, RiskStatus


@dataclass(frozen=True)
class RiskPolicy:
    observe_after: timedelta = timedelta(hours=2)
    check_after: timedelta = timedelta(hours=4)
    gateway_timeout: timedelta = timedelta(minutes=30)


def assess_risk(
    events: Iterable[Event],
    now: datetime,
    *,
    away_until: datetime | None = None,
    policy: RiskPolicy = RiskPolicy(),
) -> RiskAssessment:
    """Assess a resident's state using an explainable, deterministic policy."""

    event_list = sorted(events, key=lambda event: event.occurred_at)

    if away_until is not None and now <= away_until:
        return RiskAssessment(
            status=RiskStatus.AWAY,
            reason=f"외출 일정이 {away_until.isoformat()}까지 등록되어 있습니다.",
            next_action="예정 귀가 시각 이후 실내 활동을 다시 확인합니다.",
            last_activity_at=_last_activity(event_list),
            inactive_minutes=None,
        )

    last_heartbeat = _last_time(event_list, EventType.GATEWAY_HEARTBEAT)
    if last_heartbeat is None or now - last_heartbeat > policy.gateway_timeout:
        return RiskAssessment(
            status=RiskStatus.DEVICE_CHECK_REQUIRED,
            reason="게이트웨이 하트비트가 기준시간 내 수신되지 않았습니다.",
            next_action="대상자 안전 확인과 기기 연결 상태 점검을 분리해 진행합니다.",
            last_activity_at=_last_activity(event_list),
            inactive_minutes=None,
        )

    last_activity = _last_activity(event_list)
    if last_activity is None:
        return RiskAssessment(
            status=RiskStatus.CHECKING_RESIDENT,
            reason="수신된 생활 신호가 없습니다.",
            next_action="AI 스피커로 본인 확인을 시작합니다.",
            last_activity_at=None,
            inactive_minutes=None,
        )

    inactive_for = now - last_activity
    inactive_minutes = max(0, int(inactive_for.total_seconds() // 60))

    if inactive_for >= policy.check_after:
        status = RiskStatus.CHECKING_RESIDENT
        reason = f"마지막 생활 신호 이후 {inactive_minutes}분이 지났습니다."
        next_action = "AI 스피커로 본인 확인을 시작합니다."
    elif inactive_for > policy.observe_after:
        status = RiskStatus.OBSERVING
        reason = f"평소 활동 시간대에 {inactive_minutes}분 동안 생활 신호가 없습니다."
        next_action = "추가 생활 신호를 관찰하고 확인 기준 도달 여부를 계산합니다."
    else:
        status = RiskStatus.NORMAL
        reason = f"최근 {inactive_minutes}분 이내에 생활 신호가 확인되었습니다."
        next_action = "현재 상태를 유지합니다."

    return RiskAssessment(
        status=status,
        reason=reason,
        next_action=next_action,
        last_activity_at=last_activity,
        inactive_minutes=inactive_minutes,
    )


def _last_activity(events: list[Event]) -> datetime | None:
    activities = [event.occurred_at for event in events if event.is_lifestyle_signal]
    return max(activities, default=None)


def _last_time(events: list[Event], event_type: EventType) -> datetime | None:
    matches = [event.occurred_at for event in events if event.event_type is event_type]
    return max(matches, default=None)
