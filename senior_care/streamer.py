from __future__ import annotations

import json
import time
from datetime import datetime, timedelta, timezone
from typing import Callable, Iterable
from urllib.request import Request, urlopen
from uuid import uuid4

from .models import DeviceHealth, Event, EventType
from .simulator import DEVICE_BY_EVENT, Scenario


LIFESTYLE_EVENTS = (
    EventType.MOTION_DETECTED,
    EventType.REFRIGERATOR_DOOR_OPEN,
    EventType.LIGHT_ON,
    EventType.TV_ON,
)


def stream_events(
    api_url: str,
    scenario: Scenario,
    *,
    count: int = 12,
    interval: float = 1.0,
    resident_id: str = "resident-001",
    now_provider: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
    sender: Callable[[str, dict], None] | None = None,
    sleeper: Callable[[float], None] = time.sleep,
) -> list[Event]:
    """Send a small live event sequence to the API and return what was sent."""

    post = sender or _post_json
    events: list[Event] = []
    for index in range(count):
        event = _live_event(scenario, index, now_provider(), resident_id)
        post(f"{api_url.rstrip('/')}/events", event.to_dict())
        events.append(event)
        if index < count - 1:
            sleeper(interval)
    return events


def _live_event(
    scenario: Scenario, index: int, now: datetime, resident_id: str
) -> Event:
    if scenario is Scenario.INACTIVITY:
        event_type = (
            EventType.REFRIGERATOR_DOOR_OPEN
            if index == 0
            else EventType.GATEWAY_HEARTBEAT
        )
        occurred_at = now - timedelta(hours=5) if index == 0 else now
        device_health = DeviceHealth.NORMAL
    elif scenario is Scenario.DEVICE_OUTAGE:
        event_type = (
            EventType.MOTION_DETECTED if index == 0 else EventType.GATEWAY_HEARTBEAT
        )
        occurred_at = now - timedelta(hours=2) if index == 0 else now
        device_health = DeviceHealth.NORMAL if index == 0 else DeviceHealth.OFFLINE
    elif scenario is Scenario.AWAY:
        event_type = (
            EventType.FRONT_DOOR_OPEN
            if index == 0
            else EventType.GATEWAY_HEARTBEAT
        )
        occurred_at = now
        device_health = DeviceHealth.NORMAL
    else:
        event_type = LIFESTYLE_EVENTS[index % len(LIFESTYLE_EVENTS)]
        occurred_at = now
        device_health = DeviceHealth.NORMAL

    return Event(
        event_id=f"live-{uuid4().hex[:12]}",
        resident_id=resident_id,
        device_id=DEVICE_BY_EVENT[event_type],
        event_type=event_type,
        occurred_at=occurred_at,
        device_health=device_health,
    )


def _post_json(url: str, payload: dict) -> None:
    request = Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urlopen(request, timeout=5) as response:
        if response.status >= 400:
            raise RuntimeError(f"event API returned HTTP {response.status}")
