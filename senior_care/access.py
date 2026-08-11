from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Optional


class Role(str, Enum):
    ADMIN = "ADMIN"
    SOCIAL_WORKER = "SOCIAL_WORKER"
    GUARDIAN = "GUARDIAN"


@dataclass(frozen=True)
class DemoIdentity:
    user_id: str
    name: str
    role: Role
    region: str
    resident_ids: tuple[str, ...]
    permissions: tuple[str, ...]
    token: str

    def can_access_resident(self, resident_id: str) -> bool:
        return self.role is Role.ADMIN or resident_id in self.resident_ids

    def can(self, permission: str) -> bool:
        return self.role is Role.ADMIN or permission in self.permissions


DEMO_IDENTITIES = {
    "worker-seongbuk": DemoIdentity(
        user_id="worker-seongbuk",
        name="서지현 사회복지사",
        role=Role.SOCIAL_WORKER,
        region="성북구 2권역",
        resident_ids=("resident-001", "resident-002", "resident-003", "resident-004"),
        permissions=(
            "READ_RESIDENT",
            "EVALUATE_RESIDENT",
            "MANAGE_INCIDENT",
            "MANAGE_CONSENT",
            "READ_ANALYTICS",
        ),
        token="demo-token-worker-seongbuk",
    ),
    "guardian-park": DemoIdentity(
        user_id="guardian-park",
        name="박은정 보호자",
        role=Role.GUARDIAN,
        region="가족 연결 계정",
        resident_ids=("resident-001",),
        permissions=("READ_RESIDENT", "RESPOND_INCIDENT", "MANAGE_CONSENT"),
        token="demo-token-guardian-park",
    ),
    "admin-demo": DemoIdentity(
        user_id="admin-demo",
        name="안심결 운영관리자",
        role=Role.ADMIN,
        region="전체 권역",
        resident_ids=(
            "resident-001",
            "resident-002",
            "resident-003",
            "resident-004",
            "resident-005",
            "resident-006",
        ),
        permissions=(
            "READ_RESIDENT",
            "EVALUATE_RESIDENT",
            "MANAGE_INCIDENT",
            "RESPOND_INCIDENT",
            "MANAGE_POLICY",
            "MANAGE_CONSENT",
            "READ_ANALYTICS",
        ),
        token="demo-token-admin",
    ),
}

IDENTITIES_BY_TOKEN = {
    identity.token: identity for identity in DEMO_IDENTITIES.values()
}


def demo_login(user_id: str) -> Optional[DemoIdentity]:
    return DEMO_IDENTITIES.get(user_id)


def authenticate(authorization: Optional[str]) -> Optional[DemoIdentity]:
    if not authorization:
        return None
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token:
        return None
    return IDENTITIES_BY_TOKEN.get(token)
