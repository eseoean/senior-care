# Senior Care API

가상 생활 센서 이벤트를 수신하고 대상자의 상태, 외출 일정, 안전 확인 사건을 관리하는 프로토타입 API입니다.

## 실행

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
uvicorn senior_care.api.app:app --reload
```

로컬 서버를 실행하면 `http://127.0.0.1:8000/docs`에서 모든 스키마와 API를 직접 호출할 수 있습니다.

## 데모 인증과 권한

포트폴리오에서 서버 측 권한 검사를 시연하기 위해 고정된 데모 계정을 제공합니다. 실제 비밀번호 인증이나 운영용 토큰이 아닙니다.

### `POST /auth/demo-login`

```json
{ "user_id": "worker-seongbuk" }
```

지원 계정:

- `worker-seongbuk`: 성북구 2권역의 `resident-001`~`004` 조회·평가·사건 처리
- `guardian-park`: 연결 가족 `resident-001` 조회와 안전 응답 기록
- `admin-demo`: 전체 대상자와 모든 데모 권한

응답의 `token`을 보호된 API에 전달합니다.

```bash
curl http://127.0.0.1:8000/residents/resident-001/status \
  -H "Authorization: Bearer demo-token-worker-seongbuk"
```

토큰이 없거나 잘못되면 `401`, 허용되지 않은 대상자나 작업이면 `403`을 반환합니다. 이벤트 수신 `POST /events`와 상태 점검 `GET /health`는 가상 기기 연동 시연을 위해 인증 대상에서 제외했습니다.

### `GET /auth/me`

현재 데모 계정의 역할, 권역, 접근 가능한 대상자 ID와 권한 목록을 반환합니다.

## 감사 로그

### `GET /audit-logs`

대상자 상태·이벤트·생활 패턴 조회와 사건 처리처럼 개인정보 접근 또는 상태 변경에 해당하는 작업을 SQLite에 기록합니다. 각 기록은 행위자 ID와 역할, 작업, 리소스 종류와 ID, `ALLOWED` 또는 `DENIED` 결과, 세부 설명과 생성 시각을 포함합니다.

```bash
curl "http://127.0.0.1:8000/audit-logs?outcome=DENIED&limit=20" \
  -H "Authorization: Bearer demo-token-admin"
```

```json
{
  "logs": [
    {
      "audit_id": "aud-3fb735604b52",
      "actor_id": "guardian-park",
      "actor_role": "GUARDIAN",
      "action": "ACCESS_RESIDENT",
      "resource_type": "RESIDENT",
      "resource_id": "resident-002",
      "outcome": "DENIED",
      "detail": "role scope does not include resident",
      "created_at": "2026-08-10T03:20:00+00:00"
    }
  ],
  "count": 1
}
```

관리자는 모든 역할의 로그를 조회하고, 사회복지사와 보호자는 자신의 계정에서 발생한 로그만 조회합니다. `outcome`은 `ALLOWED` 또는 `DENIED`, `limit`은 1~500입니다. 로그인 실패도 `UNKNOWN` 역할의 거부 기록으로 보존합니다.

## 시간 형식

모든 시각은 ISO 8601 형식을 사용하고 시간대 오프셋을 반드시 포함합니다.

```text
2026-08-10T12:00:00+09:00
```

시간대가 없는 `2026-08-10T12:00:00`과 같은 값은 `422 Unprocessable Entity`로 거부합니다.

## 이벤트 수신

### `POST /events`

```json
{
  "event_id": "evt-demo-001",
  "resident_id": "resident-001",
  "device_id": "refrigerator-01",
  "event_type": "REFRIGERATOR_DOOR_OPEN",
  "occurred_at": "2026-08-10T11:30:00+09:00",
  "device_health": "NORMAL"
}
```

성공 시 `202 Accepted`를 반환합니다. 네트워크 재시도로 같은 이벤트가 다시 전달되어도 한 번만 저장하며 응답의 `created`가 `false`가 됩니다. 동일한 `event_id`에 서로 다른 내용이 들어오면 `409 Conflict`를 반환합니다.

### `GET /events`

전체 대상자의 이벤트를 수신 시각 역순으로 반환합니다. `after`에 시간대가 포함된 ISO 8601 시각을 전달하면 해당 시각 이후 서버에 수신된 이벤트만 조회할 수 있습니다. 대시보드는 이 엔드포인트를 2초마다 호출해 실시간 피드를 갱신합니다.

```bash
curl "http://127.0.0.1:8000/events?limit=20"
```

로컬 대시보드 연결을 위해 `http://localhost:3000`과 `http://127.0.0.1:3000`은 CORS 허용 목록에 포함됩니다. 다른 주소는 서버의 `SENIOR_CARE_CORS_ORIGINS` 환경변수에 쉼표로 구분해 추가할 수 있습니다.

동의 상태가 `PAUSED` 또는 `WITHDRAWN`인 대상자의 새로운 이벤트는 `409 Conflict`와 `CONSENT_INACTIVE` 코드를 반환합니다. 이미 저장된 동일 이벤트 ID의 재전송은 새 수집이 아니므로 기존 응답을 그대로 반환합니다.

## 생활 신호 수집 동의

### `GET /residents/{resident_id}/consent`

현재 수집 동의 상태, 변경 사유·기록자·시각과 전체 변경 이력을 반환합니다. 현재 상태는 다음 중 하나입니다.

- `ACTIVE`: 신규 생활 신호 수집 허용
- `PAUSED`: 일시적으로 신규 수집 중지
- `WITHDRAWN`: 동의 철회로 신규 수집 중지

### `POST /residents/{resident_id}/consent`

현재 역할의 접근 범위 안에서 대상자의 의사를 대신 기록합니다. 사회복지사·보호자·관리자 모두 `MANAGE_CONSENT` 권한을 가지지만, 보호자는 연결된 대상자만 변경할 수 있습니다.

```json
{
  "status": "WITHDRAWN",
  "reason": "대상자 요청에 따라 생활 신호 수집 동의를 철회함",
  "changed_at": "2026-08-10T12:30:00+09:00"
}
```

변경 전후 상태는 `consent_history`에 보존되고 작업은 감사 로그에도 기록됩니다. 철회 이후 기존 사건·감사 이력은 정책에 따라 유지하되 신규 센서 이벤트만 차단합니다.

지원 이벤트 종류:

- `REFRIGERATOR_DOOR_OPEN`
- `LIGHT_ON`
- `FRONT_DOOR_OPEN`
- `MOTION_DETECTED`
- `TV_ON`
- `GATEWAY_HEARTBEAT`

## 대상자 상태

### `GET /residents/{resident_id}/status`

선택 쿼리 `at`으로 평가 기준 시각을 지정할 수 있습니다. 지정하지 않으면 서버의 현재 UTC 시각을 사용합니다.

```json
{
  "resident_id": "resident-001",
  "status": "NORMAL",
  "reason": "최근 30분 이내에 생활 신호가 확인되었습니다.",
  "next_action": "현재 상태를 유지합니다.",
  "last_activity_at": "2026-08-10T11:30:00+09:00",
  "inactive_minutes": 30,
  "evaluated_at": "2026-08-10T12:00:00+09:00"
}
```

상태 값:

- `NORMAL`: 최근 생활 신호가 있음
- `OBSERVING`: 2시간 초과 무신호
- `CHECKING_RESIDENT`: 4시간 이상 무신호, 본인 확인 필요
- `DEVICE_CHECK_REQUIRED`: 게이트웨이 하트비트 단절
- `AWAY`: 등록된 외출 시간

### `GET /residents/{resident_id}/events`

최근 이벤트를 발생 시각 역순으로 반환합니다. `limit`은 1~500이며 기본값은 100입니다.

### `GET /residents/{resident_id}/pattern`

현재 날짜를 제외한 과거 생활 신호를 날짜별로 묶어 개인별 기준선을 계산합니다. 최소 3일의 데이터가 필요하며, 7일 이상이면 중간, 14일 이상이면 높은 신뢰도로 표시합니다.

```json
{
  "resident_id": "resident-001",
  "status": "DEVIATION",
  "confidence": "MEDIUM",
  "sample_days": 7,
  "typical_first_activity": "08:00",
  "typical_last_activity": "21:10",
  "median_daily_signals": 18,
  "typical_gap_minutes": 65,
  "personalized_observe_after_minutes": 130,
  "current_inactive_minutes": 210,
  "deviation_minutes": 80,
  "insight": "평소 활동 간격 기준보다 80분 늦어 추가 관찰이 필요합니다.",
  "evaluated_at": "2026-08-10T12:00:00+09:00"
}
```

개인화 관찰 기준은 과거 신호 간격 중앙값의 2배를 사용하되 90~240분 범위로 제한합니다. 이 값은 설명 가능한 보조 지표이며, 기존 4시간 안전 확인 기준이나 담당자의 판단을 자동으로 대체하지 않습니다.

## 외출 등록

### `POST /residents/{resident_id}/away`

```json
{
  "away_until": "2026-08-10T18:00:00+09:00"
}
```

기준 시각이 `away_until` 이전이면 실내 무신호 대신 `AWAY` 상태를 반환합니다.

## 위험 평가와 사건

### `POST /residents/{resident_id}/evaluations`

현재 데이터를 평가합니다. 결과가 `CHECKING_RESIDENT`이면 열려 있는 안전 확인 사건을 생성합니다. 같은 대상자에게 이미 열린 사건이 있으면 중복 생성하지 않습니다.

상태 조회인 `GET /status`는 데이터를 변경하지 않으며, 사건 생성은 이 엔드포인트에서만 수행합니다.

## 자동 모니터링

### `POST /monitoring/runs`

현재 데모 역할이 접근할 수 있는 등록 대상자를 한 번에 평가합니다. `CHECKING_RESIDENT` 대상자에게 열린 사건이 없으면 새 확인 사건을 만들고, 이미 열린 사건이 있으면 중복 생성하지 않습니다. 사회복지사는 담당 권역, 관리자는 전체 대상자를 실행할 수 있으며 보호자는 `403`을 반환합니다.

```bash
curl -X POST \
  "http://127.0.0.1:8000/monitoring/runs?at=2026-08-10T12:00:00%2B09:00" \
  -H "Authorization: Bearer demo-token-worker-seongbuk"
```

응답에는 평가 대상 수, `NORMAL`·`OBSERVING`·`CHECKING_RESIDENT`·`DEVICE_CHECK_REQUIRED`·`AWAY`별 집계, 새 사건 생성 수와 대상자별 판정 결과가 포함됩니다.

### `GET /monitoring/runs`

최근 실행 이력을 평가 시각 역순으로 반환합니다. 사회복지사는 자신이 실행한 담당 권역 기록만 보고, 관리자는 모든 기록을 조회합니다. `limit`은 1~100이며 기본값은 20입니다.

운영 환경에서는 외부 스케줄러가 `python -m senior_care monitor` 또는 이 API를 정해진 간격으로 호출하도록 연결할 수 있습니다. 현재 포트폴리오 배포는 실제 백그라운드 작업을 계속 실행하지 않습니다.

## 운영 KPI

### `GET /analytics/summary`

조회 역할의 담당 범위에 한정해 최근 7~90일 운영 성과를 집계합니다. 사회복지사는 담당 권역, 관리자는 전체 대상자를 보며 보호자는 기관 운영 통계에 접근할 수 없습니다.

```bash
curl "http://127.0.0.1:8000/analytics/summary?days=30" \
  -H "Authorization: Bearer demo-token-worker-seongbuk"
```

응답에는 다음 지표와 일별 추세가 포함됩니다.

- 수신 생활 이벤트와 생성 안전 사건 수
- 안전 확인 종료율과 AI 스피커 자동 종료율
- 알림 발송부터 담당자 수락까지 평균 시간
- 1순위 미수락 후 다음 연락망 자동 승계율
- 장기 미해결 사건과 현재 수집 중지·철회 대상 수

`period_start`는 조회 시작일 00시, `period_end`는 마지막 조회일 다음 날 00시이며 종료 시각은 집계에서 제외됩니다. 사건이나 수락 기록이 없는 비율·평균값은 각각 `0`과 `null`로 반환해 값이 없음을 과장하지 않습니다.

### `GET /incidents`

사건을 최근 갱신 순으로 반환합니다. `status=OPEN`, `status=RESOLVED_SAFE`, `status=ESCALATED` 쿼리로 필터링할 수 있습니다.

### `GET /incidents/{incident_id}`

안전 확인 사건의 현재 상태를 반환합니다.

사건 상태:

- `OPEN`: 확인 진행 중
- `RESOLVED_SAFE`: 안전 확인 완료
- `ESCALATED`: 도움 요청 또는 미응답으로 상위 대응 필요

### `POST /incidents/{incident_id}/responses`

```json
{
  "responder_type": "GUARDIAN",
  "response_type": "SAFE",
  "note": "전화로 안전을 확인함",
  "responded_at": "2026-08-10T12:05:00+09:00"
}
```

`responder_type`은 `RESIDENT`, `GUARDIAN`, `SOCIAL_WORKER` 중 하나이며, `response_type`은 `SAFE`, `HELP_NEEDED`, `NO_RESPONSE` 중 하나입니다.

- `SAFE` 응답은 사건을 `RESOLVED_SAFE`로 종료합니다.
- `HELP_NEEDED`와 `NO_RESPONSE`는 사건을 `ESCALATED`로 전환합니다.
- 이미 종료된 사건에 다시 응답하면 `409 Conflict`를 반환합니다.

### `POST /incidents/{incident_id}/speaker-checks`

AI 스피커 확인 결과를 기록하고 다음 조치를 결정합니다.

```json
{
  "response_type": "NO_RESPONSE",
  "attempt": 1
}
```

- `SAFE`: 사건을 `RESOLVED_SAFE`로 종료하고 외부 알림을 만들지 않습니다.
- `NO_RESPONSE`, `attempt: 1`: 사건을 `OPEN`으로 유지하고 2차 확인으로 진행합니다.
- `NO_RESPONSE`, `attempt: 2`: 사건을 `ESCALATED`로 바꾸고 정책의 1순위 대상에게 연락 기록을 만듭니다.
- `HELP_NEEDED`: 즉시 `ESCALATED`로 바꾸고 같은 순차 연락을 시작합니다.

알림은 포트폴리오용 SQLite 로그이며 실제 문자나 앱 푸시를 전송하지 않습니다.

## 연락 순서와 자동 승계

### `GET /escalation-policy`

현재 수락 제한시간과 연락 순서를 반환합니다. 기본 정책은 보호자 SMS → 담당 사회복지사 앱 알림 → 당직 관리자 앱 알림이며, 각 단계는 앞선 연락이 제한시간 안에 수락되지 않았을 때만 실행됩니다.

### `POST /escalation-policy`

관리자만 정책을 변경할 수 있습니다. `acknowledge_timeout_minutes`는 각 연락 단계의 수락 대기시간이며, `contacts`의 `step_order`는 1부터 중복 없이 지정합니다.

```json
{
  "acknowledge_timeout_minutes": 15,
  "contacts": [
    {"step_order": 1, "recipient_type": "GUARDIAN", "channel": "SMS", "label": "1순위 보호자"},
    {"step_order": 2, "recipient_type": "SOCIAL_WORKER", "channel": "PUSH", "label": "지역 담당 사회복지사"},
    {"step_order": 3, "recipient_type": "ADMIN", "channel": "PUSH", "label": "당직 운영관리자"}
  ]
}
```

### `POST /escalations/process`

수락 기한이 지난 `SENT` 연락을 `EXPIRED`로 바꾸고 다음 순서의 알림을 생성합니다. 사회복지사는 담당 대상자 범위만 처리하며 관리자는 전체를 처리할 수 있습니다. 운영 환경에서는 이 엔드포인트를 정기 스케줄러가 호출하도록 연결합니다.

### `POST /incidents/{incident_id}/acknowledgements`

현재 연락 단계의 수신자가 사건을 수락합니다. 보호자와 사회복지사는 자신의 순서만 수락할 수 있고 관리자는 모든 순서를 수락할 수 있습니다. 수락된 시도는 `ACKNOWLEDGED`가 되며 이후 단계로 자동 승계되지 않습니다.

### `GET /incidents/{incident_id}/activity`

사건의 기본 정보와 시간순 AI 스피커·담당자 응답, 알림 로그, 연락 단계별 수락 상태를 함께 반환합니다. 대시보드의 사건 타임라인에 사용할 수 있습니다.

## 데이터 저장

기본 SQLite 파일은 `data/senior_care.db`입니다. 데이터베이스와 WAL 파일은 Git에 포함되지 않습니다. 테스트는 각 테스트마다 임시 데이터베이스를 만들어 서로 영향을 주지 않습니다.

감사 로그와 자동 모니터링 이력은 실제 조회 조건에 맞춘 복합 인덱스를 사용합니다. 미수락 연락은 부분 인덱스로 기한이 지난 항목만 빠르게 조회합니다. 현재 버전은 포트폴리오용 단일 프로세스 프로토타입이며, 운영 인증 제공자·마이그레이션 도구·정기 스케줄러 연결은 후속 단계에서 추가합니다.
