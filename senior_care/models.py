from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime
from enum import Enum
from typing import Any


class EventType(str, Enum):
    REFRIGERATOR_DOOR_OPEN = "REFRIGERATOR_DOOR_OPEN"
    LIGHT_ON = "LIGHT_ON"
    FRONT_DOOR_OPEN = "FRONT_DOOR_OPEN"
    MOTION_DETECTED = "MOTION_DETECTED"
    TV_ON = "TV_ON"
    GATEWAY_HEARTBEAT = "GATEWAY_HEARTBEAT"


class DeviceHealth(str, Enum):
    NORMAL = "NORMAL"
    OFFLINE = "OFFLINE"


class RiskStatus(str, Enum):
    NORMAL = "NORMAL"
    OBSERVING = "OBSERVING"
    CHECKING_RESIDENT = "CHECKING_RESIDENT"
    DEVICE_CHECK_REQUIRED = "DEVICE_CHECK_REQUIRED"
    AWAY = "AWAY"


@dataclass(frozen=True)
class Event:
    event_id: str
    resident_id: str
    device_id: str
    event_type: EventType
    occurred_at: datetime
    device_health: DeviceHealth = DeviceHealth.NORMAL

    @property
    def is_lifestyle_signal(self) -> bool:
        return self.event_type is not EventType.GATEWAY_HEARTBEAT

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["event_type"] = self.event_type.value
        data["occurred_at"] = self.occurred_at.isoformat()
        data["device_health"] = self.device_health.value
        return data


@dataclass(frozen=True)
class RiskAssessment:
    status: RiskStatus
    reason: str
    next_action: str
    last_activity_at: datetime | None
    inactive_minutes: int | None

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["status"] = self.status.value
        data["last_activity_at"] = (
            self.last_activity_at.isoformat() if self.last_activity_at else None
        )
        return data
