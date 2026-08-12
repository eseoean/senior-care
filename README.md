# Senior Care

독거노인의 일상적인 생활 신호를 바탕으로 장시간 무활동을 감지하고, 본인 확인과 보호자·사회복지사 알림으로 이어지는 과정을 실험하는 포트폴리오 프로젝트입니다.

실제 IoT 센서를 설치하는 대신 재현 가능한 가상 이벤트를 생성해 다음 문제를 구현하고 검증합니다.

- 냉장고, 전등, 현관문, 움직임 센서의 가상 생활 이벤트 생성
- 기기 장애와 실제 생활 무신호 구분
- 최근 활동과 임계시간에 따른 위험 상태 판정
- AI 스피커 확인 및 보호자→사회복지사→관리자 순차 연락
- 수락 제한시간과 자동 승계 정책 설정
- 대상자별 생활 신호 수집 동의·일시중지·철회와 변경 이력
- 기간·담당 권역별 안전 대응 KPI와 일별 추세
- 역할별 접근·조치 결과를 남기는 SQLite 감사 로그
- 등록 대상자를 일괄 평가하고 실행 이력을 남기는 자동 모니터링 실행기
- 동일 시나리오를 반복 재현할 수 있는 테스트 환경 제공

> 이 프로젝트는 의료기기나 실제 긴급신고 시스템이 아닌 학습·포트폴리오용 프로토타입입니다.

## 포트폴리오 바로가기

- [포트폴리오 케이스 스터디](./PORTFOLIO.md) — 문제 정의, 역할, 의사결정, 결과와 회고
- [시스템 아키텍처](./docs/ARCHITECTURE.md) — 구성요소, 데이터 흐름, 저장 구조와 보안 경계
- [5분 시연 가이드](./docs/DEMO_GUIDE.md) — 발표 순서, 설명 예시와 예상 질문
- [배포된 대시보드](https://ansimgyeol-senior-care.rookies13-hsc.chatgpt.site/) — 가상 데이터 기반 인터랙티브 데모

## 동작 흐름

```mermaid
flowchart LR
    A["가상 센서 이벤트"] --> B["이벤트 수집"]
    B --> C["위험 상태 판정"]
    C -->|정상| D["상태 갱신"]
    C -->|장시간 무신호| E["AI 스피커 확인"]
    E -->|응답| D
    E -->|미응답| F["보호자·사회복지사 알림"]
    C -->|게이트웨이 단절| G["기기 점검 알림"]
```

## 설치

Python 3.9 이상이 필요합니다. 가상 센서 시뮬레이터는 표준 라이브러리만 사용하고, API 서버는 FastAPI와 Uvicorn을 사용합니다.

시뮬레이터만 실행할 때는 별도 설치가 필요 없습니다. API까지 실행하려면 프로젝트 전용 가상환경을 준비합니다.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
```

## 가상 센서 시뮬레이터

```bash
python3 -m senior_care simulate --scenario normal --seed 42
python3 -m senior_care simulate --scenario inactivity --seed 42
python3 -m senior_care simulate --scenario device-outage --seed 42
```

실행 중인 API로 현재 시각의 이벤트를 연속 전송할 수도 있습니다.

```bash
python3 -m senior_care stream \
  --scenario inactivity \
  --api-url http://127.0.0.1:8000 \
  --count 12 \
  --interval 1
```

저장된 모든 대상자를 한 번 자동 평가하고 실행 이력을 남길 수 있습니다.

```bash
python3 -m senior_care monitor \
  --database data/senior_care.db \
  --at 2026-08-10T12:00:00+09:00
```

생성한 이벤트를 JSON Lines 파일로 저장할 수도 있습니다.

```bash
python3 -m senior_care simulate \
  --scenario inactivity \
  --seed 42 \
  --output data/generated/inactivity.jsonl
```

테스트 실행:

```bash
python -m unittest discover -s tests -v
```

## FastAPI 서버

서버 실행:

```bash
source .venv/bin/activate
uvicorn senior_care.api.app:app --reload
```

- API 주소: `http://127.0.0.1:8000`
- Swagger UI: `http://127.0.0.1:8000/docs`
- OpenAPI JSON: `http://127.0.0.1:8000/openapi.json`
- SQLite 파일: `data/senior_care.db`

가상 이벤트 전송 예시:

```bash
curl -X POST http://127.0.0.1:8000/events \
  -H "Content-Type: application/json" \
  -d '{
    "event_id": "evt-demo-001",
    "resident_id": "resident-001",
    "device_id": "refrigerator-01",
    "event_type": "REFRIGERATOR_DOOR_OPEN",
    "occurred_at": "2026-08-10T11:30:00+09:00",
    "device_health": "NORMAL"
  }'
```

상태 조회:

```bash
curl "http://127.0.0.1:8000/residents/resident-001/status?at=2026-08-10T12:00:00%2B09:00"
```

주요 엔드포인트:

| Method | 경로 | 역할 |
|---|---|---|
| `GET` | `/health` | 서버 상태 확인 |
| `POST` | `/auth/demo-login` | 역할별 포트폴리오 데모 토큰 발급 |
| `GET` | `/auth/me` | 현재 데모 역할과 접근 범위 확인 |
| `POST` | `/events` | 가상 센서 이벤트 수신 |
| `GET` | `/events` | 실시간 이벤트 피드 조회 |
| `GET` | `/residents/{id}/events` | 최근 생활 이벤트 조회 |
| `GET` | `/residents/{id}/status` | 현재 위험 상태 조회 |
| `GET` | `/residents/{id}/pattern` | 개인별 생활 패턴 기준선과 편차 조회 |
| `GET` | `/residents/{id}/consent` | 생활 신호 수집 동의 상태와 변경 이력 조회 |
| `POST` | `/residents/{id}/consent` | 수집 재개·일시중지·동의 철회 기록 |
| `POST` | `/residents/{id}/away` | 외출 일정 등록 |
| `POST` | `/residents/{id}/evaluations` | 위험 평가 및 확인 사건 생성 |
| `GET` | `/incidents` | 사건 목록과 상태별 필터 조회 |
| `GET` | `/incidents/{id}` | 사건 상태 조회 |
| `GET` | `/incidents/{id}/activity` | 응답과 알림 이력 조회 |
| `POST` | `/incidents/{id}/speaker-checks` | AI 스피커 1·2차 확인과 자동 승계 |
| `POST` | `/incidents/{id}/acknowledgements` | 현재 연락 대상자의 사건 수락 기록 |
| `POST` | `/incidents/{id}/responses` | 본인·보호자·사회복지사 확인 결과 기록 |
| `GET` | `/escalation-policy` | 연락 순서와 수락 제한시간 조회 |
| `POST` | `/escalation-policy` | 관리자용 자동 승계 정책 변경 |
| `POST` | `/escalations/process` | 제한시간이 지난 연락을 다음 순서로 승계 |
| `GET` | `/audit-logs` | 역할 범위에 따른 접근·조치 감사 로그 조회 |
| `POST` | `/monitoring/runs` | 현재 역할의 담당 대상자 일괄 안전 평가 |
| `GET` | `/monitoring/runs` | 자동 평가 실행 이력과 대상자별 결과 조회 |
| `GET` | `/analytics/summary` | 기간·역할 범위별 운영 KPI와 일별 추세 조회 |

상세 요청과 응답 예시는 [API 문서](./docs/API.md)를 참고합니다.

## 사회복지사 대시보드

`dashboard/`에는 가상 대상자의 안전 상태를 모니터링하는 반응형 웹 대시보드가 있습니다.

```bash
cd dashboard
npm install
npm run dev
```

브라우저에서 `http://localhost:3000`을 열면 다음 기능을 시연할 수 있습니다.

- 위험 단계별 현황 요약과 필터
- 긴급 확인 대상 우선 노출
- 대상자별 생활 신호 타임라인
- 연결 기기 상태와 보호자 연락망
- 사회복지사 확인 업무 수락
- AI 스피커 확인부터 보호자·담당자 알림까지 사건 워크플로 시연
- 대상자별 평소 활동 시간·신호 간격·현재 편차 인사이트
- 가상 실시간 이벤트 피드와 최근 60초 수신량
- 일상·주의·긴급 시나리오 전환 및 수신 일시정지
- 역할별 허용·거부 이력을 보여주는 운영 감사 로그
- 자동 평가 결과·상태 분포·새 사건 생성 수와 최근 실행 이력
- 보호자→사회복지사→관리자 연락 순서, 수락 제한시간 설정과 자동 승계 시연
- 대상자별 수집 동의 상태, 최소 수집 항목과 철회 후 신규 이벤트 차단 시연
- 7·30·90일 운영 KPI, 생활 신호·사건 추세와 장기 미해결 현황

현재 대시보드는 실제 개인정보나 센서 정보가 아닌 포트폴리오용 가상 데이터를 사용합니다. `NEXT_PUBLIC_API_BASE_URL`을 설정하면 로컬 FastAPI의 이벤트 피드와 연결할 수 있습니다.
화면 상단의 역할 전환으로 사회복지사·보호자·관리자별 대상자 범위와 사건 조치 권한 차이를 시연할 수 있습니다.

## 시나리오

| 시나리오 | 설명 | 예상 판정 |
|---|---|---|
| `normal` | 최근까지 여러 생활 신호가 발생 | `NORMAL` |
| `inactivity` | 평소 활동 시간대에 4시간 이상 생활 신호 없음 | `CHECKING_RESIDENT` |
| `device-outage` | 생활 신호와 게이트웨이 하트비트가 함께 단절 | `DEVICE_CHECK_REQUIRED` |
| `away` | 외출 일정이 등록된 상태에서 실내 신호 없음 | `AWAY` |

시뮬레이션 기준 시각은 기본적으로 `2026-08-10T12:00:00+09:00`으로 고정되어 있어 같은 seed로 동일한 결과를 재현할 수 있습니다.

## 판정 정책

현재 프로토타입은 설명 가능한 규칙 기반 판정을 사용합니다.

1. 등록된 외출 시간이라면 `AWAY`
2. 게이트웨이 하트비트가 30분 넘게 없다면 `DEVICE_CHECK_REQUIRED`
3. 마지막 생활 신호가 2시간 이내라면 `NORMAL`
4. 2시간 초과 4시간 미만이면 `OBSERVING`
5. 4시간 이상이면 `CHECKING_RESIDENT`

판정 결과에는 상태뿐 아니라 마지막 활동 시각, 경과시간, 판단 근거와 다음 조치가 포함됩니다. 실제 서비스에서는 수면시간, 개인별 생활 패턴, 요일, 외출·입원 일정과 기관별 대응 정책을 추가로 반영해야 합니다.

## 프로젝트 구조

```text
.
├── README.md
├── PORTFOLIO.md                # 포트폴리오 케이스 스터디
├── SERVICE_PLAN.md             # 전체 서비스 기획서
├── docs/
│   ├── API.md                  # API 사용 예시
│   ├── ARCHITECTURE.md         # 시스템·데이터 아키텍처
│   └── DEMO_GUIDE.md           # 5분 발표·시연 흐름
├── dashboard/                  # 사회복지사용 React 대시보드
├── pyproject.toml
├── senior_care/
│   ├── __init__.py
│   ├── __main__.py             # CLI 진입점
│   ├── api/
│   │   ├── app.py              # FastAPI 엔드포인트
│   │   └── schemas.py          # 요청·응답 스키마
│   ├── models.py               # 이벤트·판정 모델
│   ├── patterns.py             # 개인별 생활 패턴 기준선 분석
│   ├── escalation.py           # 제한시간 기반 순차 연락 승계
│   ├── repository.py           # SQLite 저장소
│   ├── risk.py                 # 규칙 기반 위험 판정
│   ├── simulator.py            # 재현 가능한 가상 이벤트 시나리오
│   └── streamer.py             # 실행 중인 API용 실시간 이벤트 전송기
└── tests/
    ├── test_api.py
    ├── test_risk.py
    └── test_simulator.py
```

## 데이터 예시

```json
{"event_id":"evt-0001","resident_id":"resident-001","device_id":"refrigerator-01","event_type":"REFRIGERATOR_DOOR_OPEN","occurred_at":"2026-08-10T08:12:00+09:00","device_health":"NORMAL"}
```

이벤트에는 실제 이름, 주소, 연락처와 같은 개인정보를 넣지 않습니다. 모든 식별자는 가상 값입니다.

## 개발 로드맵

- [x] 서비스 기획 및 위험 단계 정의
- [x] 가상 센서 이벤트 생성기
- [x] 규칙 기반 위험 판정과 단위 테스트
- [x] REST API 및 SQLite 이벤트 저장소
- [x] 사회복지사용 모니터링 대시보드
- [x] AI 스피커 응답 시뮬레이션
- [x] 연락 순서·수락 제한시간 설정과 자동 승계 워크플로
- [x] 개인정보 동의·철회 이력과 신규 생활 신호 수집 차단
- [x] 기관·기간·역할 범위별 운영 KPI와 추세 대시보드
- [x] 개인별 생활 패턴 보조 모델
- [x] 포트폴리오용 역할·권한과 담당 권역 분리
- [x] SQLite 기반 역할별 감사 로그
- [x] 전체 대상자 자동 평가 실행기와 실행 이력
- [ ] 운영 인증 제공자 연동
- [ ] 운영 환경 정기 스케줄러 연결

상세 기획은 [SERVICE_PLAN.md](./SERVICE_PLAN.md)에서 확인할 수 있습니다.
