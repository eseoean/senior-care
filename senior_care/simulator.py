from __future__ import annotations

from datetime import datetime, timedelta
from enum import Enum
from random import Random

from .models import DeviceHealth, Event, EventType


class Scenario(str, Enum):
    NORMAL = "normal"
    INACTIVITY = "inactivity"
    DEVICE_OUTAGE = "device-outage"
    AWAY = "away"


DEVICE_BY_EVENT = {
    EventType.REFRIGERATOR_DOOR_OPEN: "refrigerator-01",
    EventType.LIGHT_ON: "living-room-light-01",
    EventType.FRONT_DOOR_OPEN: "front-door-01",
    EventType.MOTION_DETECTED: "living-room-motion-01",
    EventType.TV_ON: "tv-plug-01",
    EventType.GATEWAY_HEARTBEAT: "gateway-01",
}


def generate_scenario(
    scenario: Scenario,
    now: datetime,
    *,
    seed: int = 42,
    resident_id: str = "resident-001",
) -> list[Event]:
    """Generate deterministic virtual sensor events for a demo scenario."""

    random = Random(seed)
    events: list[Event] = []

    if scenario is Scenario.NORMAL:
        activity_offsets = [390, 255, 125, 35]
    elif scenario is Scenario.INACTIVITY:
        activity_offsets = [510, 420, 300]
    elif scenario is Scenario.DEVICE_OUTAGE:
        activity_offsets = [360, 250]
    else:
        activity_offsets = [430]

    activity_types = [
        EventType.LIGHT_ON,
        EventType.REFRIGERATOR_DOOR_OPEN,
        EventType.MOTION_DETECTED,
        EventType.TV_ON,
    ]

    for index, offset in enumerate(activity_offsets, start=1):
        event_type = activity_types[(index - 1) % len(activity_types)]
        jitter = random.randint(-5, 5)
        events.append(
            _event(
                index=index,
                resident_id=resident_id,
                event_type=event_type,
                occurred_at=now - timedelta(minutes=offset - jitter),
            )
        )

    if scenario is not Scenario.DEVICE_OUTAGE:
        events.append(
            _event(
                index=len(events) + 1,
                resident_id=resident_id,
                event_type=EventType.GATEWAY_HEARTBEAT,
                occurred_at=now - timedelta(minutes=2),
            )
        )
    else:
        events.append(
            _event(
                index=len(events) + 1,
                resident_id=resident_id,
                event_type=EventType.GATEWAY_HEARTBEAT,
                occurred_at=now - timedelta(minutes=75),
                device_health=DeviceHealth.OFFLINE,
            )
        )

    return sorted(events, key=lambda event: event.occurred_at)


def _event(
    *,
    index: int,
    resident_id: str,
    event_type: EventType,
    occurred_at: datetime,
    device_health: DeviceHealth = DeviceHealth.NORMAL,
) -> Event:
    return Event(
        event_id=f"evt-{index:04d}",
        resident_id=resident_id,
        device_id=DEVICE_BY_EVENT[event_type],
        event_type=event_type,
        occurred_at=occurred_at,
        device_health=device_health,
    )
