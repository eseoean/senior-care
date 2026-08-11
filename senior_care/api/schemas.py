from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, Field, field_validator

from senior_care.access import Role
from senior_care.models import DeviceHealth, EventType, RiskStatus
from senior_care.patterns import PatternConfidence, PatternStatus


def _require_timezone(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("timezone offset is required")
    return value


def _require_optional_timezone(value: Optional[datetime]) -> Optional[datetime]:
    if value is None:
        return None
    return _require_timezone(value)


class EventCreate(BaseModel):
    event_id: str = Field(min_length=1, max_length=100)
    resident_id: str = Field(min_length=1, max_length=100)
    device_id: str = Field(min_length=1, max_length=100)
    event_type: EventType
    occurred_at: datetime
    device_health: DeviceHealth = DeviceHealth.NORMAL

    _validate_occurred_at = field_validator("occurred_at")(_require_timezone)


class DemoLoginCreate(BaseModel):
    user_id: str = Field(min_length=1, max_length=100)


class DemoSessionRead(BaseModel):
    token: str
    token_type: str = "bearer"
    user_id: str
    name: str
    role: Role
    region: str
    resident_ids: List[str]
    permissions: List[str]
    is_demo: bool = True


class AuditOutcome(str, Enum):
    ALLOWED = "ALLOWED"
    DENIED = "DENIED"


class AuditLogRead(BaseModel):
    audit_id: str
    actor_id: str
    actor_role: str
    action: str
    resource_type: str
    resource_id: str
    outcome: AuditOutcome
    detail: Optional[str]
    created_at: datetime


class AuditLogListRead(BaseModel):
    logs: List[AuditLogRead]
    count: int


class MonitoringResultRead(BaseModel):
    run_id: str
    resident_id: str
    risk_status: RiskStatus
    reason: str
    incident_id: Optional[str]
    created_at: datetime


class MonitoringRunRead(BaseModel):
    run_id: str
    triggered_by: str
    trigger_type: str
    status: str
    evaluated_at: datetime
    completed_at: Optional[datetime]
    resident_count: int
    normal_count: int
    observing_count: int
    checking_count: int
    device_check_count: int
    away_count: int
    incidents_created: int
    results: List[MonitoringResultRead] = Field(default_factory=list)


class MonitoringRunListRead(BaseModel):
    runs: List[MonitoringRunRead]
    count: int


class DailyOperationalMetricRead(BaseModel):
    date: str
    events_received: int
    incidents_created: int


class OperationalSummaryRead(BaseModel):
    period_start: datetime
    period_end: datetime
    days: int
    scope_label: str
    residents_monitored: int
    events_received: int
    incidents_created: int
    resolved_safe: int
    unresolved_incidents: int
    safety_resolution_rate: float
    auto_check_success_rate: float
    average_ack_minutes: Optional[float]
    escalation_handoff_rate: float
    consent_collection_stopped: int
    trend: List[DailyOperationalMetricRead]
    evaluated_at: datetime


class EventRead(EventCreate):
    received_at: datetime


class EventAccepted(BaseModel):
    event: EventRead
    created: bool


class StatusRead(BaseModel):
    resident_id: str
    status: RiskStatus
    reason: str
    next_action: str
    last_activity_at: Optional[datetime]
    inactive_minutes: Optional[int]
    evaluated_at: datetime


class PatternRead(BaseModel):
    resident_id: str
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
    evaluated_at: datetime


class AwayCreate(BaseModel):
    away_until: datetime

    _validate_away_until = field_validator("away_until")(_require_timezone)


class AwayRead(BaseModel):
    resident_id: str
    away_until: datetime


class IncidentStatus(str, Enum):
    OPEN = "OPEN"
    RESOLVED_SAFE = "RESOLVED_SAFE"
    ESCALATED = "ESCALATED"


class IncidentRead(BaseModel):
    incident_id: str
    resident_id: str
    status: IncidentStatus
    risk_status: RiskStatus
    reason: str
    created_at: datetime
    updated_at: datetime


class EvaluationRead(BaseModel):
    assessment: StatusRead
    incident: Optional[IncidentRead]


class ResponseType(str, Enum):
    SAFE = "SAFE"
    HELP_NEEDED = "HELP_NEEDED"
    NO_RESPONSE = "NO_RESPONSE"


class ResponderType(str, Enum):
    RESIDENT = "RESIDENT"
    GUARDIAN = "GUARDIAN"
    SOCIAL_WORKER = "SOCIAL_WORKER"


class IncidentResponseCreate(BaseModel):
    responder_type: ResponderType
    response_type: ResponseType
    note: Optional[str] = Field(default=None, max_length=500)
    responded_at: Optional[datetime] = None

    _validate_responded_at = field_validator("responded_at")(_require_optional_timezone)


class IncidentResponseRead(BaseModel):
    response_id: int
    incident_id: str
    responder_type: ResponderType
    response_type: ResponseType
    note: Optional[str]
    responded_at: datetime
    incident_status: IncidentStatus


class IncidentResponseHistoryRead(BaseModel):
    response_id: int
    incident_id: str
    responder_type: ResponderType
    response_type: ResponseType
    note: Optional[str]
    responded_at: datetime


class SpeakerCheckCreate(BaseModel):
    response_type: ResponseType
    attempt: int = Field(ge=1, le=2)
    responded_at: Optional[datetime] = None

    _validate_responded_at = field_validator("responded_at")(_require_optional_timezone)


class NotificationChannel(str, Enum):
    SMS = "SMS"
    PUSH = "PUSH"


class NotificationRecipient(str, Enum):
    GUARDIAN = "GUARDIAN"
    SOCIAL_WORKER = "SOCIAL_WORKER"
    ADMIN = "ADMIN"


class NotificationStatus(str, Enum):
    SENT = "SENT"
    DELIVERED = "DELIVERED"


class NotificationRead(BaseModel):
    notification_id: str
    incident_id: str
    channel: NotificationChannel
    recipient_type: NotificationRecipient
    status: NotificationStatus
    message: str
    created_at: datetime


class SpeakerCheckRead(BaseModel):
    incident: IncidentRead
    response: IncidentResponseRead
    notifications: List[NotificationRead]
    next_action: str


class IncidentListRead(BaseModel):
    incidents: List[IncidentRead]
    count: int


class EscalationContactCreate(BaseModel):
    step_order: int = Field(ge=1, le=10)
    recipient_type: NotificationRecipient
    channel: NotificationChannel
    label: str = Field(min_length=1, max_length=100)


class EscalationPolicyCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    acknowledge_timeout_minutes: int = Field(ge=1, le=120)
    contacts: List[EscalationContactCreate] = Field(min_length=1, max_length=10)


class EscalationPolicyRead(BaseModel):
    policy_id: str
    name: str
    acknowledge_timeout_minutes: int
    updated_by: str
    updated_at: datetime
    contacts: List[EscalationContactCreate]


class EscalationAttemptStatus(str, Enum):
    SENT = "SENT"
    EXPIRED = "EXPIRED"
    ACKNOWLEDGED = "ACKNOWLEDGED"


class EscalationAttemptRead(BaseModel):
    attempt_id: str
    policy_id: str
    incident_id: str
    step_order: int
    recipient_type: NotificationRecipient
    channel: NotificationChannel
    status: EscalationAttemptStatus
    notification_id: str
    sent_at: datetime
    acknowledge_by: datetime
    acknowledged_at: Optional[datetime]


class EscalationProcessRead(BaseModel):
    processed_at: datetime
    expired_attempt_ids: List[str]
    created_attempts: List[EscalationAttemptRead]
    expired_count: int
    created_count: int


class ConsentStatus(str, Enum):
    ACTIVE = "ACTIVE"
    PAUSED = "PAUSED"
    WITHDRAWN = "WITHDRAWN"


class ConsentUpdate(BaseModel):
    status: ConsentStatus
    reason: str = Field(min_length=3, max_length=300)
    changed_at: Optional[datetime] = None

    _validate_changed_at = field_validator("changed_at")(_require_optional_timezone)


class ConsentHistoryRead(BaseModel):
    consent_id: str
    resident_id: str
    status: ConsentStatus
    scope: str
    reason: str
    changed_by: str
    changed_at: datetime


class ConsentRead(BaseModel):
    resident_id: str
    status: ConsentStatus
    scope: str
    reason: str
    changed_by: str
    changed_at: datetime
    collection_enabled: bool
    history: List[ConsentHistoryRead] = Field(default_factory=list)


class IncidentActivityRead(BaseModel):
    incident: IncidentRead
    responses: List[IncidentResponseHistoryRead]
    notifications: List[NotificationRead]
    escalation_attempts: List[EscalationAttemptRead] = Field(default_factory=list)


class ResidentEventsRead(BaseModel):
    resident_id: str
    events: List[EventRead]


class LiveEventsRead(BaseModel):
    events: List[EventRead]
    count: int
