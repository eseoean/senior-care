import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi.testclient import TestClient

from senior_care.access import demo_login
from senior_care.api.app import create_app


KST = timezone(timedelta(hours=9))
NOW = datetime(2026, 8, 10, 12, 0, tzinfo=KST)


class ApiTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary_directory = tempfile.TemporaryDirectory()
        database_path = Path(self.temporary_directory.name) / "test.db"
        self.app = create_app(database_path)
        self.worker_token = demo_login("worker-seongbuk").token
        self.guardian_token = demo_login("guardian-park").token
        self.admin_token = demo_login("admin-demo").token
        self.client = TestClient(
            self.app,
            headers={"Authorization": f"Bearer {self.worker_token}"},
        )

    def tearDown(self) -> None:
        self.client.close()
        self.temporary_directory.cleanup()

    def test_health_check(self) -> None:
        response = self.client.get("/health")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})

    def test_demo_login_returns_role_and_scope(self) -> None:
        response = self.client.post(
            "/auth/demo-login", json={"user_id": "guardian-park"}
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["role"], "GUARDIAN")
        self.assertEqual(response.json()["resident_ids"], ["resident-001"])
        self.assertTrue(response.json()["is_demo"])

    def test_protected_endpoint_requires_demo_token(self) -> None:
        self._post_event("evt-protected", "MOTION_DETECTED", 20)
        with TestClient(self.app) as unauthenticated:
            response = unauthenticated.get("/residents/resident-001/status")

        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.headers["www-authenticate"], "Bearer")

    def test_guardian_cannot_access_unassigned_resident(self) -> None:
        response = self.client.post(
            "/events",
            json={
                **self._event_payload("evt-resident-002", "MOTION_DETECTED", 20),
                "resident_id": "resident-002",
            },
        )
        self.assertEqual(response.status_code, 202)

        forbidden = self.client.get(
            "/residents/resident-002/status",
            headers={"Authorization": f"Bearer {self.guardian_token}"},
        )

        self.assertEqual(forbidden.status_code, 403)

    def test_guardian_cannot_change_away_schedule(self) -> None:
        self._post_event("evt-guardian", "MOTION_DETECTED", 20)

        response = self.client.post(
            "/residents/resident-001/away",
            json={"away_until": (NOW + timedelta(hours=1)).isoformat()},
            headers={"Authorization": f"Bearer {self.guardian_token}"},
        )

        self.assertEqual(response.status_code, 403)

    def test_consent_withdrawal_blocks_new_collection_and_keeps_history(self) -> None:
        accepted = self.client.post(
            "/events",
            json=self._event_payload("evt-consent-existing", "MOTION_DETECTED", 20),
        )
        self.assertEqual(accepted.status_code, 202)

        initial = self.client.get("/residents/resident-001/consent")
        self.assertEqual(initial.status_code, 200)
        self.assertEqual(initial.json()["status"], "ACTIVE")
        self.assertTrue(initial.json()["collection_enabled"])

        withdrawn = self.client.post(
            "/residents/resident-001/consent",
            json={
                "status": "WITHDRAWN",
                "reason": "대상자 요청에 따라 생활 신호 수집 동의를 철회함",
                "changed_at": NOW.isoformat(),
            },
            headers={"Authorization": f"Bearer {self.guardian_token}"},
        )
        self.assertEqual(withdrawn.status_code, 200)
        self.assertEqual(withdrawn.json()["status"], "WITHDRAWN")
        self.assertFalse(withdrawn.json()["collection_enabled"])
        self.assertEqual(len(withdrawn.json()["history"]), 1)
        self.assertEqual(withdrawn.json()["history"][0]["changed_by"], "guardian-park")

        rejected = self.client.post(
            "/events",
            json=self._event_payload("evt-consent-new", "LIGHT_ON", 5),
        )
        self.assertEqual(rejected.status_code, 409)
        self.assertEqual(rejected.json()["detail"]["code"], "CONSENT_INACTIVE")

        idempotent_retry = self.client.post(
            "/events",
            json=self._event_payload(
                "evt-consent-existing", "MOTION_DETECTED", 20
            ),
        )
        self.assertEqual(idempotent_retry.status_code, 202)
        self.assertFalse(idempotent_retry.json()["created"])

        resumed = self.client.post(
            "/residents/resident-001/consent",
            json={
                "status": "ACTIVE",
                "reason": "대상자가 가상 생활 신호 수집 재개에 동의함",
                "changed_at": (NOW + timedelta(minutes=10)).isoformat(),
            },
        )
        self.assertEqual(resumed.status_code, 200)
        self.assertEqual(len(resumed.json()["history"]), 2)
        resumed_event = self.client.post(
            "/events",
            json=self._event_payload("evt-consent-resumed", "LIGHT_ON", 1),
        )
        self.assertEqual(resumed_event.status_code, 202)

        audit_logs = self.client.get(
            "/audit-logs",
            headers={"Authorization": f"Bearer {self.admin_token}"},
        ).json()["logs"]
        self.assertTrue(
            any(
                log["action"] == "COLLECT_EVENT"
                and log["outcome"] == "DENIED"
                and log["resource_id"] == "resident-001"
                for log in audit_logs
            )
        )

    def test_consent_update_respects_resident_scope(self) -> None:
        response = self.client.post(
            "/events",
            json={
                **self._event_payload("evt-consent-scope", "MOTION_DETECTED", 20),
                "resident_id": "resident-002",
            },
        )
        self.assertEqual(response.status_code, 202)

        forbidden = self.client.post(
            "/residents/resident-002/consent",
            json={"status": "PAUSED", "reason": "일시 중지 요청을 대신 기록함"},
            headers={"Authorization": f"Bearer {self.guardian_token}"},
        )
        self.assertEqual(forbidden.status_code, 403)

    def test_audit_logs_capture_allowed_and_denied_access(self) -> None:
        self._post_event("evt-audit-worker", "MOTION_DETECTED", 20)
        self.client.post(
            "/events",
            json={
                **self._event_payload("evt-audit-guardian", "LIGHT_ON", 10),
                "resident_id": "resident-002",
            },
        )

        allowed = self.client.get("/residents/resident-001/status")
        denied = self.client.get(
            "/residents/resident-002/status",
            headers={"Authorization": f"Bearer {self.guardian_token}"},
        )
        guardian_logs = self.client.get(
            "/audit-logs",
            headers={"Authorization": f"Bearer {self.guardian_token}"},
        )

        self.assertEqual(allowed.status_code, 200)
        self.assertEqual(denied.status_code, 403)
        self.assertEqual(guardian_logs.status_code, 200)
        self.assertTrue(guardian_logs.json()["logs"])
        self.assertTrue(
            all(
                log["actor_id"] == "guardian-park"
                for log in guardian_logs.json()["logs"]
            )
        )
        self.assertTrue(
            any(
                log["action"] == "ACCESS_RESIDENT"
                and log["outcome"] == "DENIED"
                for log in guardian_logs.json()["logs"]
            )
        )

    def test_admin_can_review_audit_logs_across_roles(self) -> None:
        self._post_event("evt-audit-admin", "MOTION_DETECTED", 20)
        self.client.get("/residents/resident-001/status")
        self.client.get(
            "/residents/resident-002/status",
            headers={"Authorization": f"Bearer {self.guardian_token}"},
        )

        response = self.client.get(
            "/audit-logs",
            headers={"Authorization": f"Bearer {self.admin_token}"},
        )

        self.assertEqual(response.status_code, 200)
        actors = {log["actor_id"] for log in response.json()["logs"]}
        self.assertIn("worker-seongbuk", actors)
        self.assertIn("guardian-park", actors)

    def test_audit_log_outcome_filter(self) -> None:
        self.client.get(
            "/residents/resident-999/status",
            headers={"Authorization": f"Bearer {self.guardian_token}"},
        )

        response = self.client.get(
            "/audit-logs",
            params={"outcome": "DENIED"},
            headers={"Authorization": f"Bearer {self.guardian_token}"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertGreaterEqual(response.json()["count"], 1)
        self.assertTrue(
            all(log["outcome"] == "DENIED" for log in response.json()["logs"])
        )

    def test_monitoring_run_evaluates_scope_and_creates_incident_once(self) -> None:
        self._post_event("evt-monitor-old", "REFRIGERATOR_DOOR_OPEN", 260)
        self._post_event("evt-monitor-heartbeat", "GATEWAY_HEARTBEAT", 2)
        self.client.post(
            "/events",
            json={
                **self._event_payload("evt-monitor-normal", "MOTION_DETECTED", 15),
                "resident_id": "resident-002",
            },
        )
        self.client.post(
            "/events",
            json={
                **self._event_payload(
                    "evt-monitor-normal-heartbeat", "GATEWAY_HEARTBEAT", 2
                ),
                "resident_id": "resident-002",
            },
        )

        first = self.client.post(
            "/monitoring/runs", params={"at": NOW.isoformat()}
        )
        second = self.client.post(
            "/monitoring/runs", params={"at": NOW.isoformat()}
        )
        history = self.client.get("/monitoring/runs")

        self.assertEqual(first.status_code, 200)
        self.assertEqual(first.json()["resident_count"], 2)
        self.assertEqual(first.json()["normal_count"], 1)
        self.assertEqual(first.json()["checking_count"], 1)
        self.assertEqual(first.json()["incidents_created"], 1)
        self.assertEqual(second.json()["incidents_created"], 0)
        self.assertEqual(history.status_code, 200)
        self.assertEqual(history.json()["count"], 2)
        self.assertEqual(len(first.json()["results"]), 2)

    def test_guardian_cannot_run_or_read_automatic_monitoring(self) -> None:
        headers = {"Authorization": f"Bearer {self.guardian_token}"}

        create_response = self.client.post("/monitoring/runs", headers=headers)
        list_response = self.client.get("/monitoring/runs", headers=headers)

        self.assertEqual(create_response.status_code, 403)
        self.assertEqual(list_response.status_code, 403)

    def test_operational_analytics_respects_role_scope(self) -> None:
        self._post_event("evt-kpi-worker", "MOTION_DETECTED", 5)
        admin_only = self.client.post(
            "/events",
            json={
                **self._event_payload("evt-kpi-admin", "LIGHT_ON", 3),
                "resident_id": "resident-005",
            },
        )
        self.assertEqual(admin_only.status_code, 202)

        worker = self.client.get("/analytics/summary", params={"days": 7})
        admin = self.client.get(
            "/analytics/summary",
            params={"days": 7},
            headers={"Authorization": f"Bearer {self.admin_token}"},
        )
        guardian = self.client.get(
            "/analytics/summary",
            params={"days": 7},
            headers={"Authorization": f"Bearer {self.guardian_token}"},
        )

        self.assertEqual(worker.status_code, 200)
        self.assertEqual(admin.status_code, 200)
        self.assertEqual(guardian.status_code, 403)
        self.assertEqual(worker.json()["scope_label"], "성북구 2권역")
        self.assertEqual(worker.json()["residents_monitored"], 1)
        self.assertEqual(worker.json()["events_received"], 1)
        self.assertEqual(admin.json()["residents_monitored"], 2)
        self.assertEqual(admin.json()["events_received"], 2)
        self.assertEqual(len(worker.json()["trend"]), 7)

    def test_event_ingestion_is_idempotent_and_rejects_conflict(self) -> None:
        payload = self._event_payload("evt-1", "MOTION_DETECTED", 20)

        first = self.client.post("/events", json=payload)
        repeated = self.client.post("/events", json=payload)
        conflicting_payload = {**payload, "device_id": "different-device"}
        conflicting = self.client.post("/events", json=conflicting_payload)

        self.assertEqual(first.status_code, 202)
        self.assertTrue(first.json()["created"])
        self.assertEqual(repeated.status_code, 202)
        self.assertFalse(repeated.json()["created"])
        self.assertEqual(conflicting.status_code, 409)

    def test_status_and_event_timeline(self) -> None:
        self._post_event("evt-motion", "MOTION_DETECTED", 20)
        self._post_event("evt-heartbeat", "GATEWAY_HEARTBEAT", 2)

        status_response = self.client.get(
            "/residents/resident-001/status", params={"at": NOW.isoformat()}
        )
        events_response = self.client.get("/residents/resident-001/events")

        self.assertEqual(status_response.status_code, 200)
        self.assertEqual(status_response.json()["status"], "NORMAL")
        self.assertEqual(status_response.json()["inactive_minutes"], 20)
        self.assertEqual(events_response.status_code, 200)
        self.assertEqual(len(events_response.json()["events"]), 2)
        self.assertEqual(
            events_response.json()["events"][0]["event_type"], "GATEWAY_HEARTBEAT"
        )

    def test_away_schedule_changes_status(self) -> None:
        self._post_event("evt-heartbeat", "GATEWAY_HEARTBEAT", 2)
        away_until = NOW + timedelta(hours=3)

        away_response = self.client.post(
            "/residents/resident-001/away",
            json={"away_until": away_until.isoformat()},
        )
        status_response = self.client.get(
            "/residents/resident-001/status", params={"at": NOW.isoformat()}
        )

        self.assertEqual(away_response.status_code, 200)
        self.assertEqual(status_response.json()["status"], "AWAY")

    def test_evaluation_creates_and_resolves_incident(self) -> None:
        self._post_event("evt-fridge", "REFRIGERATOR_DOOR_OPEN", 260)
        self._post_event("evt-heartbeat", "GATEWAY_HEARTBEAT", 2)

        evaluation = self.client.post(
            "/residents/resident-001/evaluations", params={"at": NOW.isoformat()}
        )

        self.assertEqual(evaluation.status_code, 200)
        self.assertEqual(evaluation.json()["assessment"]["status"], "CHECKING_RESIDENT")
        incident_id = evaluation.json()["incident"]["incident_id"]

        response = self.client.post(
            f"/incidents/{incident_id}/responses",
            json={
                "responder_type": "GUARDIAN",
                "response_type": "SAFE",
                "note": "전화로 안전을 확인함",
                "responded_at": (NOW + timedelta(minutes=5)).isoformat(),
            },
        )
        incident = self.client.get(f"/incidents/{incident_id}")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["incident_status"], "RESOLVED_SAFE")
        self.assertEqual(incident.json()["status"], "RESOLVED_SAFE")

    def test_speaker_check_retries_then_escalates_with_notification_logs(self) -> None:
        incident_id = self._create_inactivity_incident()

        first = self.client.post(
            f"/incidents/{incident_id}/speaker-checks",
            json={
                "response_type": "NO_RESPONSE",
                "attempt": 1,
                "responded_at": (NOW + timedelta(minutes=1)).isoformat(),
            },
        )
        second = self.client.post(
            f"/incidents/{incident_id}/speaker-checks",
            json={
                "response_type": "NO_RESPONSE",
                "attempt": 2,
                "responded_at": (NOW + timedelta(minutes=2)).isoformat(),
            },
        )
        processed = self.client.post(
            "/escalations/process",
            params={"at": (NOW + timedelta(minutes=18)).isoformat()},
        )
        activity = self.client.get(f"/incidents/{incident_id}/activity")

        self.assertEqual(first.status_code, 200)
        self.assertEqual(first.json()["incident"]["status"], "OPEN")
        self.assertEqual(first.json()["notifications"], [])
        self.assertEqual(second.status_code, 200)
        self.assertEqual(second.json()["incident"]["status"], "ESCALATED")
        self.assertEqual(len(second.json()["notifications"]), 1)
        self.assertEqual(
            second.json()["notifications"][0]["recipient_type"], "GUARDIAN"
        )
        self.assertEqual(processed.status_code, 200)
        self.assertEqual(processed.json()["expired_count"], 1)
        self.assertEqual(processed.json()["created_count"], 1)
        self.assertEqual(len(activity.json()["responses"]), 2)
        self.assertEqual(len(activity.json()["notifications"]), 2)
        self.assertEqual(
            [attempt["status"] for attempt in activity.json()["escalation_attempts"]],
            ["EXPIRED", "SENT"],
        )

    def test_guardian_can_acknowledge_first_escalation_attempt(self) -> None:
        incident_id = self._create_inactivity_incident()
        self.client.post(
            f"/incidents/{incident_id}/speaker-checks",
            json={
                "response_type": "NO_RESPONSE",
                "attempt": 2,
                "responded_at": (NOW + timedelta(minutes=2)).isoformat(),
            },
        )

        acknowledged = self.client.post(
            f"/incidents/{incident_id}/acknowledgements",
            params={"at": (NOW + timedelta(minutes=3)).isoformat()},
            headers={"Authorization": f"Bearer {self.guardian_token}"},
        )
        processed = self.client.post(
            "/escalations/process",
            params={"at": (NOW + timedelta(minutes=30)).isoformat()},
        )

        self.assertEqual(acknowledged.status_code, 200)
        self.assertEqual(acknowledged.json()["status"], "ACKNOWLEDGED")
        self.assertEqual(processed.json()["created_count"], 0)

    def test_only_admin_can_update_escalation_policy(self) -> None:
        payload = {
            "name": "야간 연락 정책",
            "acknowledge_timeout_minutes": 10,
            "contacts": [
                {
                    "step_order": 1,
                    "recipient_type": "SOCIAL_WORKER",
                    "channel": "PUSH",
                    "label": "야간 당직 사회복지사",
                },
                {
                    "step_order": 2,
                    "recipient_type": "ADMIN",
                    "channel": "PUSH",
                    "label": "운영관리자",
                },
            ],
        }

        forbidden = self.client.post("/escalation-policy", json=payload)
        updated = self.client.post(
            "/escalation-policy",
            json=payload,
            headers={"Authorization": f"Bearer {self.admin_token}"},
        )
        visible = self.client.get("/escalation-policy")

        self.assertEqual(forbidden.status_code, 403)
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.json()["acknowledge_timeout_minutes"], 10)
        self.assertEqual(len(updated.json()["contacts"]), 2)
        self.assertEqual(visible.json()["name"], "야간 연락 정책")

    def test_speaker_safe_response_resolves_incident(self) -> None:
        incident_id = self._create_inactivity_incident()

        response = self.client.post(
            f"/incidents/{incident_id}/speaker-checks",
            json={"response_type": "SAFE", "attempt": 1},
        )
        incidents = self.client.get("/incidents", params={"status": "RESOLVED_SAFE"})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["incident"]["status"], "RESOLVED_SAFE")
        self.assertEqual(response.json()["notifications"], [])
        self.assertEqual(incidents.json()["count"], 1)
        self.assertEqual(incidents.json()["incidents"][0]["incident_id"], incident_id)

    def test_resident_pattern_returns_personal_baseline(self) -> None:
        for day in range(1, 8):
            for hour in (8, 10, 12):
                occurred_at = (NOW - timedelta(days=day)).replace(
                    hour=hour, minute=0
                )
                response = self.client.post(
                    "/events",
                    json={
                        "event_id": f"pattern-{day}-{hour}",
                        "resident_id": "resident-001",
                        "device_id": "motion-pattern-01",
                        "event_type": "MOTION_DETECTED",
                        "occurred_at": occurred_at.isoformat(),
                        "device_health": "NORMAL",
                    },
                )
                self.assertEqual(response.status_code, 202)
        self.client.post(
            "/events",
            json={
                "event_id": "pattern-today",
                "resident_id": "resident-001",
                "device_id": "motion-pattern-01",
                "event_type": "MOTION_DETECTED",
                "occurred_at": NOW.replace(hour=9, minute=0).isoformat(),
                "device_health": "NORMAL",
            },
        )

        response = self.client.get(
            "/residents/resident-001/pattern", params={"at": NOW.isoformat()}
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["confidence"], "MEDIUM")
        self.assertEqual(response.json()["typical_first_activity"], "08:00")
        self.assertEqual(response.json()["personalized_observe_after_minutes"], 240)

    def test_unknown_resident_returns_not_found(self) -> None:
        response = self.client.get(
            "/residents/unknown/status",
            headers={"Authorization": f"Bearer {self.admin_token}"},
        )

        self.assertEqual(response.status_code, 404)

    def test_event_timestamp_requires_timezone(self) -> None:
        payload = self._event_payload("evt-naive", "MOTION_DETECTED", 20)
        payload["occurred_at"] = "2026-08-10T11:40:00"

        response = self.client.post("/events", json=payload)

        self.assertEqual(response.status_code, 422)

    def test_live_event_feed_returns_recent_events(self) -> None:
        self._post_event("evt-old", "LIGHT_ON", 60)
        self._post_event("evt-new", "MOTION_DETECTED", 5)

        response = self.client.get("/events", params={"limit": 1})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["count"], 1)
        self.assertEqual(response.json()["events"][0]["event_id"], "evt-new")

    def test_dashboard_origin_is_allowed_by_cors(self) -> None:
        response = self.client.options(
            "/events",
            headers={
                "Origin": "http://localhost:3000",
                "Access-Control-Request-Method": "GET",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.headers["access-control-allow-origin"], "http://localhost:3000"
        )

    def _post_event(self, event_id: str, event_type: str, minutes_ago: int) -> None:
        response = self.client.post(
            "/events", json=self._event_payload(event_id, event_type, minutes_ago)
        )
        self.assertEqual(response.status_code, 202)

    def _create_inactivity_incident(self) -> str:
        self._post_event(f"evt-fridge-{id(self)}", "REFRIGERATOR_DOOR_OPEN", 260)
        self._post_event(f"evt-heartbeat-{id(self)}", "GATEWAY_HEARTBEAT", 2)
        evaluation = self.client.post(
            "/residents/resident-001/evaluations", params={"at": NOW.isoformat()}
        )
        self.assertEqual(evaluation.status_code, 200)
        return evaluation.json()["incident"]["incident_id"]

    @staticmethod
    def _event_payload(event_id: str, event_type: str, minutes_ago: int) -> dict:
        return {
            "event_id": event_id,
            "resident_id": "resident-001",
            "device_id": f"device-{event_id}",
            "event_type": event_type,
            "occurred_at": (NOW - timedelta(minutes=minutes_ago)).isoformat(),
            "device_health": "NORMAL",
        }


if __name__ == "__main__":
    unittest.main()
