from __future__ import annotations

import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException, Query, Request, status
from fastapi.middleware.cors import CORSMiddleware

from senior_care.access import DemoIdentity, authenticate, demo_login
from senior_care.analytics import build_operational_summary
from senior_care.escalation import process_overdue_escalations, start_escalation
from senior_care.models import Event, RiskStatus
from senior_care.monitoring import run_monitoring
from senior_care.patterns import analyze_pattern
from senior_care.repository import (
    ConsentInactiveError,
    DuplicateEventError,
    SQLiteRepository,
)
from senior_care.risk import assess_risk

from .schemas import (
    AuditLogListRead,
    AuditLogRead,
    AwayCreate,
    AwayRead,
    ConsentRead,
    ConsentUpdate,
    DemoLoginCreate,
    DemoSessionRead,
    EscalationAttemptRead,
    EscalationPolicyCreate,
    EscalationPolicyRead,
    EscalationProcessRead,
    EvaluationRead,
    EventAccepted,
    EventCreate,
    EventRead,
    IncidentRead,
    IncidentActivityRead,
    IncidentListRead,
    IncidentResponseCreate,
    IncidentResponseRead,
    LiveEventsRead,
    MonitoringRunListRead,
    MonitoringRunRead,
    OperationalSummaryRead,
    PatternRead,
    ResidentEventsRead,
    SpeakerCheckCreate,
    SpeakerCheckRead,
    StatusRead,
)


def create_app(database_path: Path = Path("data/senior_care.db")) -> FastAPI:
    application = FastAPI(
        title="Senior Care API",
        version="0.1.0",
        description="가상 생활 센서 기반 독거노인 안전 확인 프로토타입 API",
    )
    allowed_origins = ["http://localhost:3000", "http://127.0.0.1:3000"]
    configured_origins = os.getenv("SENIOR_CARE_CORS_ORIGINS")
    if configured_origins:
        allowed_origins.extend(
            origin.strip() for origin in configured_origins.split(",") if origin.strip()
        )
    application.add_middleware(
        CORSMiddleware,
        allow_origins=allowed_origins,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Content-Type", "Authorization"],
    )
    repository = SQLiteRepository(database_path)
    repository.initialize()
    application.state.repository = repository

    @application.get("/health")
    def health() -> dict:
        return {"status": "ok"}

    @application.post("/auth/demo-login", response_model=DemoSessionRead)
    def create_demo_session(
        payload: DemoLoginCreate, request: Request
    ) -> DemoSessionRead:
        identity = demo_login(payload.user_id)
        if identity is None:
            _repository(request).record_audit(
                payload.user_id,
                "UNKNOWN",
                "DEMO_LOGIN",
                "SESSION",
                payload.user_id,
                "DENIED",
                "등록되지 않은 데모 계정",
                _now(),
            )
            raise HTTPException(status_code=404, detail="demo user not found")
        _record_audit(
            request,
            identity,
            "DEMO_LOGIN",
            "SESSION",
            identity.user_id,
            detail="데모 역할 세션 발급",
        )
        return _session_read(identity)

    @application.get("/auth/me", response_model=DemoSessionRead)
    def current_demo_session(request: Request) -> DemoSessionRead:
        return _session_read(_identity(request))

    @application.post(
        "/events",
        response_model=EventAccepted,
        status_code=status.HTTP_202_ACCEPTED,
    )
    def receive_event(payload: EventCreate, request: Request) -> EventAccepted:
        event = Event(
            event_id=payload.event_id,
            resident_id=payload.resident_id,
            device_id=payload.device_id,
            event_type=payload.event_type,
            occurred_at=payload.occurred_at,
            device_health=payload.device_health,
        )
        try:
            stored, created = _repository(request).save_event(event, _now())
        except DuplicateEventError as error:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"event_id '{error}' already exists with different data",
            ) from error
        except ConsentInactiveError as error:
            _repository(request).record_audit(
                "home-gateway",
                "DEVICE",
                "COLLECT_EVENT",
                "RESIDENT",
                error.resident_id,
                "DENIED",
                f"consent status is {error.consent_status}",
                _now(),
            )
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    "code": "CONSENT_INACTIVE",
                    "resident_id": error.resident_id,
                    "consent_status": error.consent_status,
                    "message": "new event collection is disabled",
                },
            ) from error
        return EventAccepted(event=EventRead(**stored), created=created)

    @application.get("/events", response_model=LiveEventsRead)
    def live_events(
        request: Request,
        after: Optional[datetime] = None,
        limit: int = Query(default=100, ge=1, le=500),
    ) -> LiveEventsRead:
        if after is not None:
            after = _evaluation_time(after)
        identity = _identity(request)
        events = [
            EventRead(**row)
            for row in _repository(request).list_recent_events(after=after, limit=limit)
            if identity.can_access_resident(row["resident_id"])
        ]
        return LiveEventsRead(events=events, count=len(events))

    @application.get(
        "/residents/{resident_id}/events",
        response_model=ResidentEventsRead,
    )
    def resident_events(
        resident_id: str,
        request: Request,
        limit: int = Query(default=100, ge=1, le=500),
    ) -> ResidentEventsRead:
        repository = _repository(request)
        _authorize_resident(request, resident_id)
        _require_resident(repository, resident_id)
        events = [EventRead(**row) for row in repository.list_events(resident_id, limit)]
        _record_audit(
            request, _identity(request), "READ_EVENTS", "RESIDENT", resident_id
        )
        return ResidentEventsRead(resident_id=resident_id, events=events)

    @application.get(
        "/residents/{resident_id}/consent",
        response_model=ConsentRead,
    )
    def resident_consent(resident_id: str, request: Request) -> ConsentRead:
        repository = _repository(request)
        identity = _authorize_resident(request, resident_id)
        _require_resident(repository, resident_id)
        consent = repository.get_consent(resident_id)
        if consent is None:
            raise HTTPException(status_code=404, detail="consent not found")
        _record_audit(
            request,
            identity,
            "READ_CONSENT",
            "RESIDENT",
            resident_id,
        )
        return _consent_read(consent)

    @application.post(
        "/residents/{resident_id}/consent",
        response_model=ConsentRead,
    )
    def update_resident_consent(
        resident_id: str,
        payload: ConsentUpdate,
        request: Request,
    ) -> ConsentRead:
        repository = _repository(request)
        identity = _authorize_resident(request, resident_id)
        _require_permission(
            request, identity, "MANAGE_CONSENT", "RESIDENT", resident_id
        )
        _require_resident(repository, resident_id)
        consent = repository.update_consent(
            resident_id,
            payload.status.value,
            payload.reason,
            identity.user_id,
            payload.changed_at or _now(),
        )
        _record_audit(
            request,
            identity,
            "UPDATE_CONSENT",
            "RESIDENT",
            resident_id,
            detail=f"consent status changed to {payload.status.value}",
        )
        return _consent_read(consent)

    @application.get(
        "/residents/{resident_id}/status",
        response_model=StatusRead,
    )
    def resident_status(
        resident_id: str,
        request: Request,
        at: Optional[datetime] = None,
    ) -> StatusRead:
        repository = _repository(request)
        _authorize_resident(request, resident_id)
        _require_resident(repository, resident_id)
        evaluated_at = _evaluation_time(at)
        result = _status_read(repository, resident_id, evaluated_at)
        _record_audit(
            request, _identity(request), "READ_STATUS", "RESIDENT", resident_id
        )
        return result

    @application.get(
        "/residents/{resident_id}/pattern",
        response_model=PatternRead,
    )
    def resident_pattern(
        resident_id: str,
        request: Request,
        at: Optional[datetime] = None,
    ) -> PatternRead:
        repository = _repository(request)
        _authorize_resident(request, resident_id)
        _require_resident(repository, resident_id)
        evaluated_at = _evaluation_time(at)
        baseline = analyze_pattern(repository.domain_events(resident_id), evaluated_at)
        _record_audit(
            request, _identity(request), "READ_PATTERN", "RESIDENT", resident_id
        )
        return PatternRead(
            resident_id=resident_id,
            evaluated_at=evaluated_at,
            **baseline.to_dict(),
        )

    @application.post(
        "/residents/{resident_id}/away",
        response_model=AwayRead,
    )
    def register_away(
        resident_id: str, payload: AwayCreate, request: Request
    ) -> AwayRead:
        repository = _repository(request)
        identity = _authorize_resident(request, resident_id)
        _require_permission(
            request, identity, "EVALUATE_RESIDENT", "RESIDENT", resident_id
        )
        repository.set_away_until(resident_id, payload.away_until)
        _record_audit(
            request,
            identity,
            "SET_AWAY_SCHEDULE",
            "RESIDENT",
            resident_id,
            detail=f"away_until={payload.away_until.isoformat()}",
        )
        return AwayRead(resident_id=resident_id, away_until=payload.away_until)

    @application.post(
        "/residents/{resident_id}/evaluations",
        response_model=EvaluationRead,
    )
    def evaluate_resident(
        resident_id: str,
        request: Request,
        at: Optional[datetime] = None,
    ) -> EvaluationRead:
        repository = _repository(request)
        identity = _authorize_resident(request, resident_id)
        _require_permission(
            request, identity, "EVALUATE_RESIDENT", "RESIDENT", resident_id
        )
        _require_resident(repository, resident_id)
        evaluated_at = _evaluation_time(at)
        assessment = assess_risk(
            repository.domain_events(resident_id),
            evaluated_at,
            away_until=repository.get_away_until(resident_id),
        )
        status_read = _assessment_to_status(resident_id, assessment, evaluated_at)
        incident = None
        if assessment.status is RiskStatus.CHECKING_RESIDENT:
            incident = IncidentRead(
                **repository.create_or_get_open_incident(
                    resident_id, assessment, evaluated_at
                )
            )
        _record_audit(
            request,
            identity,
            "RUN_EVALUATION",
            "RESIDENT",
            resident_id,
            detail=f"risk_status={assessment.status.value}",
        )
        return EvaluationRead(assessment=status_read, incident=incident)

    @application.get("/incidents/{incident_id}", response_model=IncidentRead)
    def incident_detail(incident_id: str, request: Request) -> IncidentRead:
        incident = _repository(request).get_incident(incident_id)
        if incident is None:
            raise HTTPException(status_code=404, detail="incident not found")
        _authorize_resident(request, incident["resident_id"])
        return IncidentRead(**incident)

    @application.get("/incidents", response_model=IncidentListRead)
    def incident_list(
        request: Request,
        status_filter: Optional[str] = Query(default=None, alias="status"),
        limit: int = Query(default=100, ge=1, le=500),
    ) -> IncidentListRead:
        if status_filter not in {None, "OPEN", "RESOLVED_SAFE", "ESCALATED"}:
            raise HTTPException(status_code=422, detail="invalid incident status")
        identity = _identity(request)
        incidents = [
            IncidentRead(**row)
            for row in _repository(request).list_incidents(status_filter, limit)
            if identity.can_access_resident(row["resident_id"])
        ]
        _record_audit(
            request,
            identity,
            "READ_INCIDENT_LIST",
            "REGION",
            identity.region,
            detail=f"returned={len(incidents)}",
        )
        return IncidentListRead(incidents=incidents, count=len(incidents))

    @application.get(
        "/incidents/{incident_id}/activity", response_model=IncidentActivityRead
    )
    def incident_activity(incident_id: str, request: Request) -> IncidentActivityRead:
        repository = _repository(request)
        incident = repository.get_incident(incident_id)
        if incident is None:
            raise HTTPException(status_code=404, detail="incident not found")
        _authorize_resident(request, incident["resident_id"])
        return IncidentActivityRead(
            incident=IncidentRead(**incident),
            responses=repository.list_incident_responses(incident_id),
            notifications=repository.list_notifications(incident_id),
            escalation_attempts=repository.list_escalation_attempts(incident_id),
        )

    @application.post(
        "/incidents/{incident_id}/responses",
        response_model=IncidentResponseRead,
    )
    def record_incident_response(
        incident_id: str,
        payload: IncidentResponseCreate,
        request: Request,
    ) -> IncidentResponseRead:
        repository = _repository(request)
        incident = repository.get_incident(incident_id)
        if incident is None:
            raise HTTPException(status_code=404, detail="incident not found")
        identity = _authorize_resident(request, incident["resident_id"])
        if not (
            identity.can("MANAGE_INCIDENT") or identity.can("RESPOND_INCIDENT")
        ):
            _record_audit(
                request,
                identity,
                "RECORD_INCIDENT_RESPONSE",
                "INCIDENT",
                incident_id,
                outcome="DENIED",
                detail="permission denied",
            )
            raise HTTPException(status_code=403, detail="permission denied")
        if incident["status"] != "OPEN":
            raise HTTPException(status_code=409, detail="incident is already closed")
        result = repository.add_incident_response(
            incident_id=incident_id,
            responder_type=payload.responder_type.value,
            response_type=payload.response_type.value,
            note=payload.note,
            responded_at=payload.responded_at or _now(),
        )
        _record_audit(
            request,
            identity,
            "RECORD_INCIDENT_RESPONSE",
            "INCIDENT",
            incident_id,
            detail=f"response_type={payload.response_type.value}",
        )
        return IncidentResponseRead(**result)

    @application.post(
        "/incidents/{incident_id}/speaker-checks",
        response_model=SpeakerCheckRead,
    )
    def run_speaker_check(
        incident_id: str,
        payload: SpeakerCheckCreate,
        request: Request,
    ) -> SpeakerCheckRead:
        repository = _repository(request)
        incident = repository.get_incident(incident_id)
        if incident is None:
            raise HTTPException(status_code=404, detail="incident not found")
        identity = _authorize_resident(request, incident["resident_id"])
        _require_permission(
            request, identity, "MANAGE_INCIDENT", "INCIDENT", incident_id
        )
        if incident["status"] != "OPEN":
            raise HTTPException(status_code=409, detail="incident is already closed")

        responded_at = payload.responded_at or _now()
        should_escalate = (
            payload.response_type.value == "HELP_NEEDED"
            or payload.response_type.value == "NO_RESPONSE" and payload.attempt == 2
        )
        if payload.response_type.value == "SAFE":
            incident_status = "RESOLVED_SAFE"
            next_action = "안전 확인 완료"
        elif should_escalate:
            incident_status = "ESCALATED"
            next_action = "보호자와 지역 담당자에게 알림 전송"
        else:
            incident_status = "OPEN"
            next_action = "AI 스피커 2차 확인"

        response = repository.add_incident_response(
            incident_id=incident_id,
            responder_type="RESIDENT",
            response_type=payload.response_type.value,
            note=f"AI 스피커 {payload.attempt}차 확인",
            responded_at=responded_at,
            incident_status=incident_status,
        )
        notifications = []
        if should_escalate:
            escalation_attempt = start_escalation(repository, incident_id, responded_at)
            notifications = [escalation_attempt["notification"]]
            policy = repository.get_escalation_policy(escalation_attempt["policy_id"])
            next_action = (
                f"{escalation_attempt['step_order']}순위 연락 · "
                f"{policy['acknowledge_timeout_minutes']}분 수락 대기"
            )
        updated = repository.get_incident(incident_id)
        _record_audit(
            request,
            identity,
            "RUN_SPEAKER_CHECK",
            "INCIDENT",
            incident_id,
            detail=f"attempt={payload.attempt};response={payload.response_type.value}",
        )
        return SpeakerCheckRead(
            incident=IncidentRead(**updated),
            response=IncidentResponseRead(**response),
            notifications=notifications,
            next_action=next_action,
        )

    @application.get("/audit-logs", response_model=AuditLogListRead)
    def audit_log_list(
        request: Request,
        outcome: Optional[str] = Query(default=None),
        limit: int = Query(default=100, ge=1, le=500),
    ) -> AuditLogListRead:
        if outcome not in {None, "ALLOWED", "DENIED"}:
            raise HTTPException(status_code=422, detail="invalid audit outcome")
        identity = _identity(request)
        actor_filter = None if identity.role.value == "ADMIN" else identity.user_id
        logs = [
            AuditLogRead(**row)
            for row in _repository(request).list_audit_logs(
                actor_id=actor_filter, outcome=outcome, limit=limit
            )
        ]
        return AuditLogListRead(logs=logs, count=len(logs))

    @application.post("/monitoring/runs", response_model=MonitoringRunRead)
    def create_monitoring_run(
        request: Request,
        at: Optional[datetime] = None,
    ) -> MonitoringRunRead:
        identity = _identity(request)
        _require_permission(
            request,
            identity,
            "EVALUATE_RESIDENT",
            "MONITORING_SCOPE",
            identity.region,
        )
        repository = _repository(request)
        evaluated_at = _evaluation_time(at)
        resident_ids = [
            resident_id
            for resident_id in repository.list_resident_ids()
            if identity.can_access_resident(resident_id)
        ]
        run = run_monitoring(
            repository,
            evaluated_at,
            triggered_by=identity.user_id,
            trigger_type="MANUAL_API",
            resident_ids=resident_ids,
        )
        _record_audit(
            request,
            identity,
            "RUN_MONITORING",
            "MONITORING_RUN",
            run["run_id"],
            detail=(
                f"residents={run['resident_count']};"
                f"incidents_created={run['incidents_created']}"
            ),
        )
        return MonitoringRunRead(**run)

    @application.get("/monitoring/runs", response_model=MonitoringRunListRead)
    def monitoring_run_list(
        request: Request,
        limit: int = Query(default=20, ge=1, le=100),
    ) -> MonitoringRunListRead:
        identity = _identity(request)
        _require_permission(
            request,
            identity,
            "EVALUATE_RESIDENT",
            "MONITORING_SCOPE",
            identity.region,
        )
        repository = _repository(request)
        actor_filter = None if identity.role.value == "ADMIN" else identity.user_id
        runs = []
        for row in repository.list_monitoring_runs(actor_filter, limit):
            row["results"] = repository.list_monitoring_results(row["run_id"])
            runs.append(MonitoringRunRead(**row))
        _record_audit(
            request,
            identity,
            "READ_MONITORING_RUNS",
            "MONITORING_SCOPE",
            identity.region,
            detail=f"returned={len(runs)}",
        )
        return MonitoringRunListRead(runs=runs, count=len(runs))

    @application.get("/analytics/summary", response_model=OperationalSummaryRead)
    def operational_summary(
        request: Request,
        days: int = Query(default=30, ge=7, le=90),
        at: Optional[datetime] = None,
    ) -> OperationalSummaryRead:
        identity = _identity(request)
        _require_permission(
            request,
            identity,
            "READ_ANALYTICS",
            "ANALYTICS_SCOPE",
            identity.region,
        )
        repository = _repository(request)
        resident_ids = [
            resident_id
            for resident_id in repository.list_resident_ids()
            if identity.can_access_resident(resident_id)
        ]
        evaluated_at = _evaluation_time(at)
        summary = build_operational_summary(
            repository,
            resident_ids,
            days,
            evaluated_at,
            identity.region,
        )
        _record_audit(
            request,
            identity,
            "READ_ANALYTICS",
            "ANALYTICS_SCOPE",
            identity.region,
            detail=f"days={days};residents={len(resident_ids)}",
        )
        return OperationalSummaryRead(**summary)

    @application.get("/escalation-policy", response_model=EscalationPolicyRead)
    def escalation_policy(request: Request) -> EscalationPolicyRead:
        identity = _identity(request)
        _require_permission(
            request, identity, "MANAGE_INCIDENT", "ESCALATION_POLICY", "default"
        )
        policy = _repository(request).get_escalation_policy()
        return EscalationPolicyRead(**policy)

    @application.post("/escalation-policy", response_model=EscalationPolicyRead)
    def update_escalation_policy(
        payload: EscalationPolicyCreate, request: Request
    ) -> EscalationPolicyRead:
        identity = _identity(request)
        _require_permission(
            request, identity, "MANAGE_POLICY", "ESCALATION_POLICY", "default"
        )
        orders = [contact.step_order for contact in payload.contacts]
        if len(set(orders)) != len(orders):
            raise HTTPException(status_code=422, detail="step_order must be unique")
        policy = _repository(request).replace_escalation_policy(
            payload.name,
            payload.acknowledge_timeout_minutes,
            [contact.model_dump(mode="json") for contact in payload.contacts],
            identity.user_id,
            _now(),
        )
        _record_audit(
            request,
            identity,
            "UPDATE_ESCALATION_POLICY",
            "ESCALATION_POLICY",
            "default",
            detail=(
                f"timeout={payload.acknowledge_timeout_minutes};"
                f"contacts={len(payload.contacts)}"
            ),
        )
        return EscalationPolicyRead(**policy)

    @application.post("/escalations/process", response_model=EscalationProcessRead)
    def process_escalations(
        request: Request,
        at: Optional[datetime] = None,
    ) -> EscalationProcessRead:
        identity = _identity(request)
        _require_permission(
            request, identity, "MANAGE_INCIDENT", "ESCALATION_QUEUE", identity.region
        )
        repository = _repository(request)
        processed_at = _evaluation_time(at)
        resident_ids = [
            resident_id
            for resident_id in repository.list_resident_ids()
            if identity.can_access_resident(resident_id)
        ]
        result = process_overdue_escalations(
            repository, processed_at, resident_ids=resident_ids
        )
        _record_audit(
            request,
            identity,
            "PROCESS_ESCALATIONS",
            "ESCALATION_QUEUE",
            identity.region,
            detail=(
                f"expired={result['expired_count']};created={result['created_count']}"
            ),
        )
        return EscalationProcessRead(**result)

    @application.post(
        "/incidents/{incident_id}/acknowledgements",
        response_model=EscalationAttemptRead,
    )
    def acknowledge_escalation(
        incident_id: str,
        request: Request,
        at: Optional[datetime] = None,
    ) -> EscalationAttemptRead:
        repository = _repository(request)
        incident = repository.get_incident(incident_id)
        if incident is None:
            raise HTTPException(status_code=404, detail="incident not found")
        identity = _authorize_resident(request, incident["resident_id"])
        if not (
            identity.can("MANAGE_INCIDENT") or identity.can("RESPOND_INCIDENT")
        ):
            raise HTTPException(status_code=403, detail="permission denied")
        acknowledged = repository.acknowledge_escalation_attempt(
            incident_id, identity.role.value, _evaluation_time(at)
        )
        if acknowledged is None:
            raise HTTPException(
                status_code=409,
                detail="no active escalation attempt for this role",
            )
        _record_audit(
            request,
            identity,
            "ACKNOWLEDGE_ESCALATION",
            "ESCALATION_ATTEMPT",
            acknowledged["attempt_id"],
            detail=f"incident_id={incident_id}",
        )
        return EscalationAttemptRead(**acknowledged)

    return application


def _repository(request: Request) -> SQLiteRepository:
    return request.app.state.repository


def _identity(request: Request) -> DemoIdentity:
    identity = authenticate(request.headers.get("Authorization"))
    if identity is None:
        raise HTTPException(
            status_code=401,
            detail="valid demo bearer token is required",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return identity


def _authorize_resident(request: Request, resident_id: str) -> DemoIdentity:
    identity = _identity(request)
    if not identity.can_access_resident(resident_id):
        _record_audit(
            request,
            identity,
            "ACCESS_RESIDENT",
            "RESIDENT",
            resident_id,
            outcome="DENIED",
            detail="role scope does not include resident",
        )
        raise HTTPException(status_code=403, detail="resident access denied")
    return identity


def _require_permission(
    request: Request,
    identity: DemoIdentity,
    permission: str,
    resource_type: str,
    resource_id: str,
) -> None:
    if not identity.can(permission):
        _record_audit(
            request,
            identity,
            permission,
            resource_type,
            resource_id,
            outcome="DENIED",
            detail="permission denied",
        )
        raise HTTPException(status_code=403, detail="permission denied")


def _record_audit(
    request: Request,
    identity: DemoIdentity,
    action: str,
    resource_type: str,
    resource_id: str,
    *,
    outcome: str = "ALLOWED",
    detail: Optional[str] = None,
) -> None:
    _repository(request).record_audit(
        identity.user_id,
        identity.role.value,
        action,
        resource_type,
        resource_id,
        outcome,
        detail,
        _now(),
    )


def _session_read(identity: DemoIdentity) -> DemoSessionRead:
    return DemoSessionRead(
        token=identity.token,
        user_id=identity.user_id,
        name=identity.name,
        role=identity.role,
        region=identity.region,
        resident_ids=list(identity.resident_ids),
        permissions=list(identity.permissions),
        is_demo=True,
    )


def _require_resident(repository: SQLiteRepository, resident_id: str) -> None:
    if not repository.resident_exists(resident_id):
        raise HTTPException(status_code=404, detail="resident not found")


def _consent_read(consent: dict) -> ConsentRead:
    return ConsentRead(
        **consent,
        collection_enabled=consent["status"] == "ACTIVE",
    )


def _status_read(
    repository: SQLiteRepository, resident_id: str, evaluated_at: datetime
) -> StatusRead:
    assessment = assess_risk(
        repository.domain_events(resident_id),
        evaluated_at,
        away_until=repository.get_away_until(resident_id),
    )
    return _assessment_to_status(resident_id, assessment, evaluated_at)


def _assessment_to_status(resident_id, assessment, evaluated_at) -> StatusRead:
    return StatusRead(
        resident_id=resident_id,
        status=assessment.status,
        reason=assessment.reason,
        next_action=assessment.next_action,
        last_activity_at=assessment.last_activity_at,
        inactive_minutes=assessment.inactive_minutes,
        evaluated_at=evaluated_at,
    )


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _evaluation_time(value: Optional[datetime]) -> datetime:
    if value is None:
        return _now()
    if value.tzinfo is None or value.utcoffset() is None:
        raise HTTPException(status_code=422, detail="timezone offset is required for 'at'")
    return value


app = create_app()
