from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from uuid import uuid4

from .models import DeviceHealth, Event, EventType, RiskAssessment


OPEN = "OPEN"
RESOLVED_SAFE = "RESOLVED_SAFE"
ESCALATED = "ESCALATED"


class DuplicateEventError(Exception):
    """Raised when an event ID already exists with different data."""


class ConsentInactiveError(Exception):
    """Raised when new collection is disabled for a resident."""

    def __init__(self, resident_id: str, consent_status: str) -> None:
        self.resident_id = resident_id
        self.consent_status = consent_status
        super().__init__(resident_id)


class SQLiteRepository:
    def __init__(self, database_path: Path) -> None:
        self.database_path = database_path

    def initialize(self) -> None:
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS residents (
                    resident_id TEXT PRIMARY KEY,
                    away_until TEXT
                );

                CREATE TABLE IF NOT EXISTS events (
                    event_id TEXT PRIMARY KEY,
                    resident_id TEXT NOT NULL,
                    device_id TEXT NOT NULL,
                    event_type TEXT NOT NULL,
                    occurred_at TEXT NOT NULL,
                    received_at TEXT NOT NULL,
                    device_health TEXT NOT NULL,
                    FOREIGN KEY (resident_id) REFERENCES residents(resident_id)
                );

                CREATE INDEX IF NOT EXISTS idx_events_resident_occurred
                    ON events(resident_id, occurred_at DESC);

                CREATE INDEX IF NOT EXISTS idx_events_resident_received
                    ON events(resident_id, received_at DESC);

                CREATE TABLE IF NOT EXISTS incidents (
                    incident_id TEXT PRIMARY KEY,
                    resident_id TEXT NOT NULL,
                    status TEXT NOT NULL,
                    risk_status TEXT NOT NULL,
                    reason TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    FOREIGN KEY (resident_id) REFERENCES residents(resident_id)
                );

                CREATE INDEX IF NOT EXISTS idx_incidents_resident_status
                    ON incidents(resident_id, status);

                CREATE INDEX IF NOT EXISTS idx_incidents_resident_created
                    ON incidents(resident_id, created_at DESC);

                CREATE TABLE IF NOT EXISTS incident_responses (
                    response_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    incident_id TEXT NOT NULL,
                    responder_type TEXT NOT NULL,
                    response_type TEXT NOT NULL,
                    note TEXT,
                    responded_at TEXT NOT NULL,
                    FOREIGN KEY (incident_id) REFERENCES incidents(incident_id)
                );

                CREATE TABLE IF NOT EXISTS notification_logs (
                    notification_id TEXT PRIMARY KEY,
                    incident_id TEXT NOT NULL,
                    channel TEXT NOT NULL,
                    recipient_type TEXT NOT NULL,
                    status TEXT NOT NULL,
                    message TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (incident_id) REFERENCES incidents(incident_id)
                );

                CREATE INDEX IF NOT EXISTS idx_notification_logs_incident
                    ON notification_logs(incident_id, created_at);

                CREATE INDEX IF NOT EXISTS idx_incident_responses_incident_type
                    ON incident_responses(incident_id, responder_type, response_type);

                CREATE TABLE IF NOT EXISTS audit_logs (
                    audit_id TEXT PRIMARY KEY,
                    actor_id TEXT NOT NULL,
                    actor_role TEXT NOT NULL,
                    action TEXT NOT NULL,
                    resource_type TEXT NOT NULL,
                    resource_id TEXT NOT NULL,
                    outcome TEXT NOT NULL,
                    detail TEXT,
                    created_at TEXT NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_audit_logs_created_at
                    ON audit_logs(created_at DESC);

                CREATE INDEX IF NOT EXISTS idx_audit_logs_actor_created
                    ON audit_logs(actor_id, created_at DESC);

                CREATE TABLE IF NOT EXISTS monitoring_runs (
                    run_id TEXT PRIMARY KEY,
                    triggered_by TEXT NOT NULL,
                    trigger_type TEXT NOT NULL,
                    status TEXT NOT NULL,
                    evaluated_at TEXT NOT NULL,
                    completed_at TEXT,
                    resident_count INTEGER NOT NULL DEFAULT 0,
                    normal_count INTEGER NOT NULL DEFAULT 0,
                    observing_count INTEGER NOT NULL DEFAULT 0,
                    checking_count INTEGER NOT NULL DEFAULT 0,
                    device_check_count INTEGER NOT NULL DEFAULT 0,
                    away_count INTEGER NOT NULL DEFAULT 0,
                    incidents_created INTEGER NOT NULL DEFAULT 0
                );

                CREATE INDEX IF NOT EXISTS idx_monitoring_runs_actor_completed
                    ON monitoring_runs(triggered_by, completed_at DESC);

                CREATE TABLE IF NOT EXISTS monitoring_results (
                    run_id TEXT NOT NULL,
                    resident_id TEXT NOT NULL,
                    risk_status TEXT NOT NULL,
                    reason TEXT NOT NULL,
                    incident_id TEXT,
                    created_at TEXT NOT NULL,
                    PRIMARY KEY (run_id, resident_id),
                    FOREIGN KEY (run_id) REFERENCES monitoring_runs(run_id),
                    FOREIGN KEY (resident_id) REFERENCES residents(resident_id),
                    FOREIGN KEY (incident_id) REFERENCES incidents(incident_id)
                );

                CREATE INDEX IF NOT EXISTS idx_monitoring_results_resident_created
                    ON monitoring_results(resident_id, created_at DESC);

                CREATE TABLE IF NOT EXISTS escalation_policies (
                    policy_id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    acknowledge_timeout_minutes INTEGER NOT NULL,
                    updated_by TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS escalation_contacts (
                    policy_id TEXT NOT NULL,
                    step_order INTEGER NOT NULL,
                    recipient_type TEXT NOT NULL,
                    channel TEXT NOT NULL,
                    label TEXT NOT NULL,
                    PRIMARY KEY (policy_id, step_order),
                    FOREIGN KEY (policy_id) REFERENCES escalation_policies(policy_id)
                );

                CREATE TABLE IF NOT EXISTS escalation_attempts (
                    attempt_id TEXT PRIMARY KEY,
                    policy_id TEXT NOT NULL,
                    incident_id TEXT NOT NULL,
                    step_order INTEGER NOT NULL,
                    recipient_type TEXT NOT NULL,
                    channel TEXT NOT NULL,
                    status TEXT NOT NULL,
                    notification_id TEXT NOT NULL,
                    sent_at TEXT NOT NULL,
                    acknowledge_by TEXT NOT NULL,
                    acknowledged_at TEXT,
                    UNIQUE (incident_id, step_order),
                    FOREIGN KEY (policy_id) REFERENCES escalation_policies(policy_id),
                    FOREIGN KEY (incident_id) REFERENCES incidents(incident_id),
                    FOREIGN KEY (notification_id) REFERENCES notification_logs(notification_id)
                );

                CREATE INDEX IF NOT EXISTS idx_escalation_attempts_pending_deadline
                    ON escalation_attempts(acknowledge_by)
                    WHERE status = 'SENT';

                CREATE TABLE IF NOT EXISTS resident_consents (
                    resident_id TEXT PRIMARY KEY,
                    status TEXT NOT NULL,
                    scope TEXT NOT NULL,
                    reason TEXT NOT NULL,
                    changed_by TEXT NOT NULL,
                    changed_at TEXT NOT NULL,
                    FOREIGN KEY (resident_id) REFERENCES residents(resident_id)
                );

                CREATE TABLE IF NOT EXISTS consent_history (
                    consent_id TEXT PRIMARY KEY,
                    resident_id TEXT NOT NULL,
                    status TEXT NOT NULL,
                    scope TEXT NOT NULL,
                    reason TEXT NOT NULL,
                    changed_by TEXT NOT NULL,
                    changed_at TEXT NOT NULL,
                    FOREIGN KEY (resident_id) REFERENCES residents(resident_id)
                );

                CREATE INDEX IF NOT EXISTS idx_consent_history_resident_changed
                    ON consent_history(resident_id, changed_at DESC);
                """
            )
            initialized_at = datetime.now(timezone.utc).isoformat()
            connection.execute(
                """
                INSERT OR IGNORE INTO escalation_policies(
                    policy_id, name, acknowledge_timeout_minutes, updated_by, updated_at
                ) VALUES ('default', '성북구 기본 연락 정책', 15, 'system', ?)
                """,
                (initialized_at,),
            )
            connection.executemany(
                """
                INSERT OR IGNORE INTO escalation_contacts(
                    policy_id, step_order, recipient_type, channel, label
                ) VALUES ('default', ?, ?, ?, ?)
                """,
                (
                    (1, "GUARDIAN", "SMS", "1순위 보호자"),
                    (2, "SOCIAL_WORKER", "PUSH", "지역 담당 사회복지사"),
                    (3, "ADMIN", "PUSH", "당직 운영관리자"),
                ),
            )
            connection.execute(
                """
                INSERT OR IGNORE INTO resident_consents(
                    resident_id, status, scope, reason, changed_by, changed_at
                )
                SELECT resident_id, 'ACTIVE', 'LIVING_SIGNAL',
                       '포트폴리오 가상 데이터 기본 동의', 'system', ?
                FROM residents
                """,
                (initialized_at,),
            )
            connection.execute("PRAGMA optimize")

    def save_event(self, event: Event, received_at: datetime) -> Tuple[Dict[str, Any], bool]:
        payload = {
            **event.to_dict(),
            "received_at": received_at.isoformat(),
        }
        with self._connect() as connection:
            connection.execute(
                "INSERT OR IGNORE INTO residents(resident_id) VALUES (?)",
                (event.resident_id,),
            )
            connection.execute(
                """
                INSERT OR IGNORE INTO resident_consents(
                    resident_id, status, scope, reason, changed_by, changed_at
                ) VALUES (?, 'ACTIVE', 'LIVING_SIGNAL', ?, 'system', ?)
                """,
                (
                    event.resident_id,
                    "포트폴리오 가상 데이터 기본 동의",
                    received_at.isoformat(),
                ),
            )
            existing = connection.execute(
                "SELECT * FROM events WHERE event_id = ?", (event.event_id,)
            ).fetchone()
            if existing is not None:
                existing_payload = dict(existing)
                comparable_keys = (
                    "event_id",
                    "resident_id",
                    "device_id",
                    "event_type",
                    "occurred_at",
                    "device_health",
                )
                if any(existing_payload[key] != payload[key] for key in comparable_keys):
                    raise DuplicateEventError(event.event_id)
                return existing_payload, False

            consent = connection.execute(
                "SELECT status FROM resident_consents WHERE resident_id = ?",
                (event.resident_id,),
            ).fetchone()
            if consent["status"] != "ACTIVE":
                raise ConsentInactiveError(event.resident_id, consent["status"])

            connection.execute(
                """
                INSERT INTO events(
                    event_id, resident_id, device_id, event_type,
                    occurred_at, received_at, device_health
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    event.event_id,
                    event.resident_id,
                    event.device_id,
                    event.event_type.value,
                    event.occurred_at.isoformat(),
                    received_at.isoformat(),
                    event.device_health.value,
                ),
            )
        return payload, True

    def get_consent(self, resident_id: str) -> Optional[Dict[str, Any]]:
        with self._connect() as connection:
            consent = connection.execute(
                "SELECT * FROM resident_consents WHERE resident_id = ?",
                (resident_id,),
            ).fetchone()
            if consent is None:
                return None
            history = connection.execute(
                """
                SELECT * FROM consent_history
                WHERE resident_id = ?
                ORDER BY changed_at DESC
                """,
                (resident_id,),
            ).fetchall()
        return {**dict(consent), "history": [dict(row) for row in history]}

    def update_consent(
        self,
        resident_id: str,
        consent_status: str,
        reason: str,
        changed_by: str,
        changed_at: datetime,
    ) -> Dict[str, Any]:
        changed_at_value = changed_at.isoformat()
        consent_id = f"con-{uuid4().hex[:12]}"
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO consent_history(
                    consent_id, resident_id, status, scope, reason,
                    changed_by, changed_at
                ) VALUES (?, ?, ?, 'LIVING_SIGNAL', ?, ?, ?)
                """,
                (
                    consent_id,
                    resident_id,
                    consent_status,
                    reason,
                    changed_by,
                    changed_at_value,
                ),
            )
            connection.execute(
                """
                INSERT INTO resident_consents(
                    resident_id, status, scope, reason, changed_by, changed_at
                ) VALUES (?, ?, 'LIVING_SIGNAL', ?, ?, ?)
                ON CONFLICT(resident_id) DO UPDATE SET
                    status = excluded.status,
                    scope = excluded.scope,
                    reason = excluded.reason,
                    changed_by = excluded.changed_by,
                    changed_at = excluded.changed_at
                """,
                (
                    resident_id,
                    consent_status,
                    reason,
                    changed_by,
                    changed_at_value,
                ),
            )
        consent = self.get_consent(resident_id)
        if consent is None:
            raise RuntimeError("consent update failed")
        return consent

    def resident_exists(self, resident_id: str) -> bool:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT 1 FROM residents WHERE resident_id = ?", (resident_id,)
            ).fetchone()
        return row is not None

    def list_resident_ids(self) -> List[str]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT resident_id FROM residents ORDER BY resident_id"
            ).fetchall()
        return [row["resident_id"] for row in rows]

    def list_events(self, resident_id: str, limit: int = 100) -> List[Dict[str, Any]]:
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT * FROM events
                WHERE resident_id = ?
                ORDER BY occurred_at DESC
                LIMIT ?
                """,
                (resident_id, limit),
            ).fetchall()
        return [dict(row) for row in rows]

    def list_recent_events(
        self, after: Optional[datetime] = None, limit: int = 100
    ) -> List[Dict[str, Any]]:
        query = "SELECT * FROM events"
        parameters: List[Any] = []
        if after is not None:
            query += " WHERE received_at > ?"
            parameters.append(after.isoformat())
        query += " ORDER BY received_at DESC LIMIT ?"
        parameters.append(limit)
        with self._connect() as connection:
            rows = connection.execute(query, parameters).fetchall()
        return [dict(row) for row in rows]

    def domain_events(self, resident_id: str) -> List[Event]:
        return [
            Event(
                event_id=row["event_id"],
                resident_id=row["resident_id"],
                device_id=row["device_id"],
                event_type=EventType(row["event_type"]),
                occurred_at=datetime.fromisoformat(row["occurred_at"]),
                device_health=DeviceHealth(row["device_health"]),
            )
            for row in self.list_events(resident_id, limit=10_000)
        ]

    def set_away_until(self, resident_id: str, away_until: datetime) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO residents(resident_id, away_until) VALUES (?, ?)
                ON CONFLICT(resident_id) DO UPDATE SET away_until = excluded.away_until
                """,
                (resident_id, away_until.isoformat()),
            )

    def get_away_until(self, resident_id: str) -> Optional[datetime]:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT away_until FROM residents WHERE resident_id = ?", (resident_id,)
            ).fetchone()
        if row is None or row["away_until"] is None:
            return None
        return datetime.fromisoformat(row["away_until"])

    def create_or_get_open_incident(
        self,
        resident_id: str,
        assessment: RiskAssessment,
        now: datetime,
    ) -> Dict[str, Any]:
        with self._connect() as connection:
            existing = connection.execute(
                """
                SELECT * FROM incidents
                WHERE resident_id = ? AND status = ?
                ORDER BY created_at DESC LIMIT 1
                """,
                (resident_id, OPEN),
            ).fetchone()
            if existing is not None:
                return dict(existing)

            incident_id = f"inc-{uuid4().hex[:12]}"
            connection.execute(
                """
                INSERT INTO incidents(
                    incident_id, resident_id, status, risk_status,
                    reason, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    incident_id,
                    resident_id,
                    OPEN,
                    assessment.status.value,
                    assessment.reason,
                    now.isoformat(),
                    now.isoformat(),
                ),
            )
            row = connection.execute(
                "SELECT * FROM incidents WHERE incident_id = ?", (incident_id,)
            ).fetchone()
        return dict(row)

    def get_open_incident(self, resident_id: str) -> Optional[Dict[str, Any]]:
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT * FROM incidents
                WHERE resident_id = ? AND status = ?
                ORDER BY created_at DESC LIMIT 1
                """,
                (resident_id, OPEN),
            ).fetchone()
        return dict(row) if row is not None else None

    def get_incident(self, incident_id: str) -> Optional[Dict[str, Any]]:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM incidents WHERE incident_id = ?", (incident_id,)
            ).fetchone()
        return dict(row) if row is not None else None

    def list_incidents(
        self, status_filter: Optional[str] = None, limit: int = 100
    ) -> List[Dict[str, Any]]:
        query = "SELECT * FROM incidents"
        parameters: List[Any] = []
        if status_filter is not None:
            query += " WHERE status = ?"
            parameters.append(status_filter)
        query += " ORDER BY updated_at DESC LIMIT ?"
        parameters.append(limit)
        with self._connect() as connection:
            rows = connection.execute(query, parameters).fetchall()
        return [dict(row) for row in rows]

    def list_incident_responses(self, incident_id: str) -> List[Dict[str, Any]]:
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT response_id, incident_id, responder_type, response_type,
                       note, responded_at
                FROM incident_responses
                WHERE incident_id = ?
                ORDER BY responded_at, response_id
                """,
                (incident_id,),
            ).fetchall()
        return [dict(row) for row in rows]

    def get_operational_metrics(
        self,
        resident_ids: List[str],
        period_start: datetime,
        period_end: datetime,
    ) -> Dict[str, Any]:
        if not resident_ids:
            return {
                "residents_monitored": 0,
                "events_received": 0,
                "incidents_created": 0,
                "resolved_safe": 0,
                "unresolved_incidents": 0,
                "auto_resolved": 0,
                "incidents_with_escalation": 0,
                "incidents_with_handoff": 0,
                "average_ack_minutes": None,
                "consent_collection_stopped": 0,
                "daily_events": [],
                "daily_incidents": [],
            }

        placeholders = ",".join("?" for _ in resident_ids)
        start_value = period_start.isoformat()
        end_value = period_end.isoformat()
        scoped_period = [*resident_ids, start_value, end_value]
        with self._connect() as connection:
            events_received = connection.execute(
                f"""
                SELECT COUNT(*) AS count
                FROM events
                WHERE resident_id IN ({placeholders})
                  AND received_at >= ? AND received_at < ?
                """,
                scoped_period,
            ).fetchone()["count"]
            incident_counts = dict(
                connection.execute(
                    f"""
                    SELECT
                        COUNT(*) AS incidents_created,
                        SUM(CASE WHEN status = 'RESOLVED_SAFE' THEN 1 ELSE 0 END)
                            AS resolved_safe,
                        SUM(CASE WHEN status IN ('OPEN', 'ESCALATED') THEN 1 ELSE 0 END)
                            AS unresolved_incidents
                    FROM incidents
                    WHERE resident_id IN ({placeholders})
                      AND created_at >= ? AND created_at < ?
                    """,
                    scoped_period,
                ).fetchone()
            )
            auto_resolved = connection.execute(
                f"""
                SELECT COUNT(DISTINCT i.incident_id) AS count
                FROM incidents i
                JOIN incident_responses r ON r.incident_id = i.incident_id
                WHERE i.resident_id IN ({placeholders})
                  AND i.created_at >= ? AND i.created_at < ?
                  AND r.responder_type = 'RESIDENT'
                  AND r.response_type = 'SAFE'
                """,
                scoped_period,
            ).fetchone()["count"]
            escalation_counts = dict(
                connection.execute(
                    f"""
                    SELECT
                        COUNT(DISTINCT CASE WHEN a.step_order >= 1 THEN i.incident_id END)
                            AS incidents_with_escalation,
                        COUNT(DISTINCT CASE WHEN a.step_order > 1 THEN i.incident_id END)
                            AS incidents_with_handoff,
                        AVG(CASE WHEN a.status = 'ACKNOWLEDGED'
                            THEN (julianday(a.acknowledged_at) - julianday(a.sent_at)) * 1440
                            END) AS average_ack_minutes
                    FROM incidents i
                    LEFT JOIN escalation_attempts a ON a.incident_id = i.incident_id
                    WHERE i.resident_id IN ({placeholders})
                      AND i.created_at >= ? AND i.created_at < ?
                    """,
                    scoped_period,
                ).fetchone()
            )
            consent_stopped = connection.execute(
                f"""
                SELECT COUNT(*) AS count
                FROM resident_consents
                WHERE resident_id IN ({placeholders}) AND status != 'ACTIVE'
                """,
                resident_ids,
            ).fetchone()["count"]
            daily_events = [
                dict(row)
                for row in connection.execute(
                    f"""
                    SELECT substr(received_at, 1, 10) AS date, COUNT(*) AS count
                    FROM events
                    WHERE resident_id IN ({placeholders})
                      AND received_at >= ? AND received_at < ?
                    GROUP BY substr(received_at, 1, 10)
                    ORDER BY date
                    """,
                    scoped_period,
                ).fetchall()
            ]
            daily_incidents = [
                dict(row)
                for row in connection.execute(
                    f"""
                    SELECT substr(created_at, 1, 10) AS date, COUNT(*) AS count
                    FROM incidents
                    WHERE resident_id IN ({placeholders})
                      AND created_at >= ? AND created_at < ?
                    GROUP BY substr(created_at, 1, 10)
                    ORDER BY date
                    """,
                    scoped_period,
                ).fetchall()
            ]

        return {
            "residents_monitored": len(resident_ids),
            "events_received": events_received,
            "incidents_created": incident_counts["incidents_created"],
            "resolved_safe": incident_counts["resolved_safe"] or 0,
            "unresolved_incidents": incident_counts["unresolved_incidents"] or 0,
            "auto_resolved": auto_resolved,
            "incidents_with_escalation": escalation_counts["incidents_with_escalation"] or 0,
            "incidents_with_handoff": escalation_counts["incidents_with_handoff"] or 0,
            "average_ack_minutes": escalation_counts["average_ack_minutes"],
            "consent_collection_stopped": consent_stopped,
            "daily_events": daily_events,
            "daily_incidents": daily_incidents,
        }

    def add_incident_response(
        self,
        incident_id: str,
        responder_type: str,
        response_type: str,
        note: Optional[str],
        responded_at: datetime,
        incident_status: Optional[str] = None,
    ) -> Dict[str, Any]:
        incident_status = incident_status or (
            RESOLVED_SAFE if response_type == "SAFE" else ESCALATED
        )
        with self._connect() as connection:
            cursor = connection.execute(
                """
                INSERT INTO incident_responses(
                    incident_id, responder_type, response_type, note, responded_at
                ) VALUES (?, ?, ?, ?, ?)
                """,
                (
                    incident_id,
                    responder_type,
                    response_type,
                    note,
                    responded_at.isoformat(),
                ),
            )
            connection.execute(
                "UPDATE incidents SET status = ?, updated_at = ? WHERE incident_id = ?",
                (incident_status, responded_at.isoformat(), incident_id),
            )
        return {
            "response_id": cursor.lastrowid,
            "incident_id": incident_id,
            "responder_type": responder_type,
            "response_type": response_type,
            "note": note,
            "responded_at": responded_at.isoformat(),
            "incident_status": incident_status,
        }

    def create_notification(
        self,
        incident_id: str,
        channel: str,
        recipient_type: str,
        status: str,
        message: str,
        created_at: datetime,
    ) -> Dict[str, Any]:
        notification_id = f"ntf-{uuid4().hex[:12]}"
        payload = {
            "notification_id": notification_id,
            "incident_id": incident_id,
            "channel": channel,
            "recipient_type": recipient_type,
            "status": status,
            "message": message,
            "created_at": created_at.isoformat(),
        }
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO notification_logs(
                    notification_id, incident_id, channel, recipient_type,
                    status, message, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                tuple(payload.values()),
            )
        return payload

    def list_notifications(self, incident_id: str) -> List[Dict[str, Any]]:
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT * FROM notification_logs
                WHERE incident_id = ?
                ORDER BY created_at, notification_id
                """,
                (incident_id,),
            ).fetchall()
        return [dict(row) for row in rows]

    def record_audit(
        self,
        actor_id: str,
        actor_role: str,
        action: str,
        resource_type: str,
        resource_id: str,
        outcome: str,
        detail: Optional[str],
        created_at: datetime,
    ) -> Dict[str, Any]:
        payload = {
            "audit_id": f"aud-{uuid4().hex[:12]}",
            "actor_id": actor_id,
            "actor_role": actor_role,
            "action": action,
            "resource_type": resource_type,
            "resource_id": resource_id,
            "outcome": outcome,
            "detail": detail,
            "created_at": created_at.isoformat(),
        }
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO audit_logs(
                    audit_id, actor_id, actor_role, action, resource_type,
                    resource_id, outcome, detail, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                tuple(payload.values()),
            )
        return payload

    def list_audit_logs(
        self,
        actor_id: Optional[str] = None,
        outcome: Optional[str] = None,
        limit: int = 100,
    ) -> List[Dict[str, Any]]:
        clauses: List[str] = []
        parameters: List[Any] = []
        if actor_id is not None:
            clauses.append("actor_id = ?")
            parameters.append(actor_id)
        if outcome is not None:
            clauses.append("outcome = ?")
            parameters.append(outcome)
        query = "SELECT * FROM audit_logs"
        if clauses:
            query += " WHERE " + " AND ".join(clauses)
        query += " ORDER BY created_at DESC LIMIT ?"
        parameters.append(limit)
        with self._connect() as connection:
            rows = connection.execute(query, parameters).fetchall()
        return [dict(row) for row in rows]

    def start_monitoring_run(
        self,
        triggered_by: str,
        trigger_type: str,
        evaluated_at: datetime,
    ) -> Dict[str, Any]:
        payload = {
            "run_id": f"run-{uuid4().hex[:12]}",
            "triggered_by": triggered_by,
            "trigger_type": trigger_type,
            "status": "RUNNING",
            "evaluated_at": evaluated_at.isoformat(),
            "completed_at": None,
            "resident_count": 0,
            "normal_count": 0,
            "observing_count": 0,
            "checking_count": 0,
            "device_check_count": 0,
            "away_count": 0,
            "incidents_created": 0,
        }
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO monitoring_runs(
                    run_id, triggered_by, trigger_type, status, evaluated_at,
                    completed_at, resident_count, normal_count, observing_count,
                    checking_count, device_check_count, away_count, incidents_created
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                tuple(payload.values()),
            )
        return payload

    def add_monitoring_result(
        self,
        run_id: str,
        resident_id: str,
        risk_status: str,
        reason: str,
        incident_id: Optional[str],
        created_at: datetime,
    ) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO monitoring_results(
                    run_id, resident_id, risk_status, reason, incident_id, created_at
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    run_id,
                    resident_id,
                    risk_status,
                    reason,
                    incident_id,
                    created_at.isoformat(),
                ),
            )

    def complete_monitoring_run(
        self,
        run_id: str,
        completed_at: datetime,
        counts: Dict[str, int],
        incidents_created: int,
    ) -> Dict[str, Any]:
        with self._connect() as connection:
            connection.execute(
                """
                UPDATE monitoring_runs
                SET status = 'COMPLETED', completed_at = ?, resident_count = ?,
                    normal_count = ?, observing_count = ?, checking_count = ?,
                    device_check_count = ?, away_count = ?, incidents_created = ?
                WHERE run_id = ?
                """,
                (
                    completed_at.isoformat(),
                    sum(counts.values()),
                    counts.get("NORMAL", 0),
                    counts.get("OBSERVING", 0),
                    counts.get("CHECKING_RESIDENT", 0),
                    counts.get("DEVICE_CHECK_REQUIRED", 0),
                    counts.get("AWAY", 0),
                    incidents_created,
                    run_id,
                ),
            )
        return self.get_monitoring_run(run_id)

    def fail_monitoring_run(self, run_id: str, completed_at: datetime) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                UPDATE monitoring_runs
                SET status = 'FAILED', completed_at = ?
                WHERE run_id = ?
                """,
                (completed_at.isoformat(), run_id),
            )

    def get_monitoring_run(self, run_id: str) -> Optional[Dict[str, Any]]:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM monitoring_runs WHERE run_id = ?", (run_id,)
            ).fetchone()
        return dict(row) if row is not None else None

    def list_monitoring_runs(
        self, triggered_by: Optional[str] = None, limit: int = 20
    ) -> List[Dict[str, Any]]:
        query = "SELECT * FROM monitoring_runs"
        parameters: List[Any] = []
        if triggered_by is not None:
            query += " WHERE triggered_by = ?"
            parameters.append(triggered_by)
        query += " ORDER BY evaluated_at DESC, run_id DESC LIMIT ?"
        parameters.append(limit)
        with self._connect() as connection:
            rows = connection.execute(query, parameters).fetchall()
        return [dict(row) for row in rows]

    def list_monitoring_results(self, run_id: str) -> List[Dict[str, Any]]:
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT run_id, resident_id, risk_status, reason, incident_id, created_at
                FROM monitoring_results
                WHERE run_id = ?
                ORDER BY resident_id
                """,
                (run_id,),
            ).fetchall()
        return [dict(row) for row in rows]

    def get_escalation_policy(self, policy_id: str = "default") -> Optional[Dict[str, Any]]:
        with self._connect() as connection:
            policy = connection.execute(
                "SELECT * FROM escalation_policies WHERE policy_id = ?", (policy_id,)
            ).fetchone()
            if policy is None:
                return None
            contacts = connection.execute(
                """
                SELECT step_order, recipient_type, channel, label
                FROM escalation_contacts
                WHERE policy_id = ?
                ORDER BY step_order
                """,
                (policy_id,),
            ).fetchall()
        result = dict(policy)
        result["contacts"] = [dict(row) for row in contacts]
        return result

    def replace_escalation_policy(
        self,
        name: str,
        acknowledge_timeout_minutes: int,
        contacts: List[Dict[str, Any]],
        updated_by: str,
        updated_at: datetime,
        policy_id: str = "default",
    ) -> Dict[str, Any]:
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO escalation_policies(
                    policy_id, name, acknowledge_timeout_minutes, updated_by, updated_at
                ) VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(policy_id) DO UPDATE SET
                    name = excluded.name,
                    acknowledge_timeout_minutes = excluded.acknowledge_timeout_minutes,
                    updated_by = excluded.updated_by,
                    updated_at = excluded.updated_at
                """,
                (
                    policy_id,
                    name,
                    acknowledge_timeout_minutes,
                    updated_by,
                    updated_at.isoformat(),
                ),
            )
            connection.execute(
                "DELETE FROM escalation_contacts WHERE policy_id = ?", (policy_id,)
            )
            connection.executemany(
                """
                INSERT INTO escalation_contacts(
                    policy_id, step_order, recipient_type, channel, label
                ) VALUES (?, ?, ?, ?, ?)
                """,
                [
                    (
                        policy_id,
                        contact["step_order"],
                        contact["recipient_type"],
                        contact["channel"],
                        contact["label"],
                    )
                    for contact in contacts
                ],
            )
        return self.get_escalation_policy(policy_id)

    def create_escalation_attempt(
        self,
        incident_id: str,
        policy_id: str,
        step_order: int,
        recipient_type: str,
        channel: str,
        sent_at: datetime,
        acknowledge_by: datetime,
        message: str,
    ) -> Dict[str, Any]:
        notification_id = f"ntf-{uuid4().hex[:12]}"
        attempt_id = f"esc-{uuid4().hex[:12]}"
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO notification_logs(
                    notification_id, incident_id, channel, recipient_type,
                    status, message, created_at
                ) VALUES (?, ?, ?, ?, 'SENT', ?, ?)
                """,
                (
                    notification_id,
                    incident_id,
                    channel,
                    recipient_type,
                    message,
                    sent_at.isoformat(),
                ),
            )
            connection.execute(
                """
                INSERT INTO escalation_attempts(
                    attempt_id, policy_id, incident_id, step_order, recipient_type,
                    channel, status, notification_id, sent_at, acknowledge_by,
                    acknowledged_at
                ) VALUES (?, ?, ?, ?, ?, ?, 'SENT', ?, ?, ?, NULL)
                """,
                (
                    attempt_id,
                    policy_id,
                    incident_id,
                    step_order,
                    recipient_type,
                    channel,
                    notification_id,
                    sent_at.isoformat(),
                    acknowledge_by.isoformat(),
                ),
            )
            row = connection.execute(
                "SELECT * FROM escalation_attempts WHERE attempt_id = ?", (attempt_id,)
            ).fetchone()
        result = dict(row)
        result["notification"] = {
            "notification_id": notification_id,
            "incident_id": incident_id,
            "channel": channel,
            "recipient_type": recipient_type,
            "status": "SENT",
            "message": message,
            "created_at": sent_at.isoformat(),
        }
        return result

    def list_escalation_attempts(self, incident_id: str) -> List[Dict[str, Any]]:
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT * FROM escalation_attempts
                WHERE incident_id = ?
                ORDER BY step_order
                """,
                (incident_id,),
            ).fetchall()
        return [dict(row) for row in rows]

    def list_overdue_escalation_attempts(
        self,
        at: datetime,
        resident_ids: Optional[List[str]] = None,
    ) -> List[Dict[str, Any]]:
        query = """
            SELECT escalation_attempts.*
            FROM escalation_attempts
            JOIN incidents USING (incident_id)
            WHERE escalation_attempts.status = 'SENT'
              AND escalation_attempts.acknowledge_by <= ?
        """
        parameters: List[Any] = [at.isoformat()]
        if resident_ids is not None:
            if not resident_ids:
                return []
            placeholders = ",".join("?" for _ in resident_ids)
            query += f" AND incidents.resident_id IN ({placeholders})"
            parameters.extend(resident_ids)
        query += " ORDER BY escalation_attempts.acknowledge_by, escalation_attempts.attempt_id"
        with self._connect() as connection:
            rows = connection.execute(query, parameters).fetchall()
        return [dict(row) for row in rows]

    def expire_escalation_attempt(self, attempt_id: str) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                UPDATE escalation_attempts
                SET status = 'EXPIRED'
                WHERE attempt_id = ? AND status = 'SENT'
                """,
                (attempt_id,),
            )

    def acknowledge_escalation_attempt(
        self,
        incident_id: str,
        actor_role: str,
        acknowledged_at: datetime,
    ) -> Optional[Dict[str, Any]]:
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT * FROM escalation_attempts
                WHERE incident_id = ? AND status = 'SENT'
                ORDER BY step_order DESC LIMIT 1
                """,
                (incident_id,),
            ).fetchone()
            if row is None:
                return None
            if actor_role != "ADMIN" and row["recipient_type"] != actor_role:
                return None
            connection.execute(
                """
                UPDATE escalation_attempts
                SET status = 'ACKNOWLEDGED', acknowledged_at = ?
                WHERE attempt_id = ?
                """,
                (acknowledged_at.isoformat(), row["attempt_id"]),
            )
            updated = connection.execute(
                "SELECT * FROM escalation_attempts WHERE attempt_id = ?",
                (row["attempt_id"],),
            ).fetchone()
        return dict(updated)

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection
