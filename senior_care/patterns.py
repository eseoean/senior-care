from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime
from enum import Enum
from statistics import median
from typing import Any, Iterable, Optional

from .models import Event


class PatternStatus(str, Enum):
    INSUFFICIENT_DATA = "INSUFFICIENT_DATA"
    WITHIN_PATTERN = "WITHIN_PATTERN"
    DEVIATION = "DEVIATION"


class PatternConfidence(str, Enum):
    INSUFFICIENT = "INSUFFICIENT"
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"


@dataclass(frozen=True)
class PatternBaseline:
    status: PatternStatus
    confidence: PatternConfidence
    sample_days: int
    typical_first_activity: Optional[str]
    typical_last_activity: Optional[str]
    median_daily_signals: Optional[int]
    typical_gap_minutes: Optional[int]
    personalized_observe_after_minutes: Optional[int]
    current_inactive_minutes: Optional[int]
    deviation_minutes: Optional[int]
    insight: str

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["status"] = self.status.value
        payload["confidence"] = self.confidence.value
        return payload


def analyze_pattern(
    events: Iterable[Event], now: datetime, *, minimum_sample_days: int = 3
) -> PatternBaseline:
    """Build an explainable personal activity baseline from prior-day signals."""

    activities = sorted(
        (
            event.occurred_at
            for event in events
            if event.is_lifestyle_signal and event.occurred_at <= now
        )
    )
    last_activity = max(activities, default=None)
    current_inactive = (
        max(0, int((now - last_activity).total_seconds() // 60))
        if last_activity is not None
        else None
    )

    historical: dict[object, list[datetime]] = {}
    for occurred_at in activities:
        if occurred_at.date() == now.date():
            continue
        historical.setdefault(occurred_at.date(), []).append(occurred_at)

    sample_days = len(historical)
    if sample_days < minimum_sample_days:
        return PatternBaseline(
            status=PatternStatus.INSUFFICIENT_DATA,
            confidence=PatternConfidence.INSUFFICIENT,
            sample_days=sample_days,
            typical_first_activity=None,
            typical_last_activity=None,
            median_daily_signals=None,
            typical_gap_minutes=None,
            personalized_observe_after_minutes=None,
            current_inactive_minutes=current_inactive,
            deviation_minutes=None,
            insight=f"기준선 생성에는 최소 {minimum_sample_days}일의 생활 신호가 필요합니다.",
        )

    first_minutes = [_minute_of_day(values[0]) for values in historical.values()]
    last_minutes = [_minute_of_day(values[-1]) for values in historical.values()]
    daily_counts = [len(values) for values in historical.values()]
    gaps = [
        int((later - earlier).total_seconds() // 60)
        for values in historical.values()
        for earlier, later in zip(values, values[1:])
        if 0 < (later - earlier).total_seconds() <= 6 * 60 * 60
    ]
    typical_gap = max(45, int(round(median(gaps)))) if gaps else 120
    observe_after = max(90, min(240, typical_gap * 2))
    deviation = (
        max(0, current_inactive - observe_after)
        if current_inactive is not None
        else None
    )
    status = (
        PatternStatus.DEVIATION
        if deviation is not None and deviation > 0
        else PatternStatus.WITHIN_PATTERN
    )
    confidence = (
        PatternConfidence.HIGH
        if sample_days >= 14
        else PatternConfidence.MEDIUM
        if sample_days >= 7
        else PatternConfidence.LOW
    )
    if status is PatternStatus.DEVIATION:
        insight = f"평소 활동 간격 기준보다 {deviation}분 늦어 추가 관찰이 필요합니다."
    else:
        insight = "현재 무활동 시간은 개인별 평소 활동 범위 안에 있습니다."

    return PatternBaseline(
        status=status,
        confidence=confidence,
        sample_days=sample_days,
        typical_first_activity=_format_minute(int(round(median(first_minutes)))),
        typical_last_activity=_format_minute(int(round(median(last_minutes)))),
        median_daily_signals=int(round(median(daily_counts))),
        typical_gap_minutes=typical_gap,
        personalized_observe_after_minutes=observe_after,
        current_inactive_minutes=current_inactive,
        deviation_minutes=deviation,
        insight=insight,
    )


def _minute_of_day(value: datetime) -> int:
    return value.hour * 60 + value.minute


def _format_minute(value: int) -> str:
    value %= 24 * 60
    return f"{value // 60:02d}:{value % 60:02d}"
