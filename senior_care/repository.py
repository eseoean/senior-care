from __future__ import annotations

import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from uuid import uuid4

from .models import DeviceHealth, Event, EventType, RiskAssessment


OPEN = "OPEN"
RESOLVED_SAFE = "RESOLVED_SAFE"
ESCALATED = "ESCALATED"


class DuplicateEventError(Exception):
    """Raised when an event ID already exists with different data."""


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
                """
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

    def resident_exists(self, resident_id: str) -> bool:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT 1 FROM residents WHERE resident_id = ?", (resident_id,)
            ).fetchone()
        return row is not None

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

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection
