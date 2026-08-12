# 안심결 시스템 아키텍처

## 1. 문서 목적

안심결 포트폴리오 MVP의 구성요소, 데이터 흐름, 저장 구조와 신뢰 경계를 설명합니다. 배포 대시보드와 로컬 FastAPI 프로토타입의 차이도 명확히 구분합니다.

## 2. 시스템 컨텍스트

```mermaid
flowchart LR
    R["독거노인\n가상 대상자"]
    G["보호자"]
    W["사회복지사"]
    A["기관 관리자"]
    S["안심결"]

    R -->|"생활 신호·안전 응답"| S
    S -->|"안부 확인"| R
    S -->|"순차 연락·수락 요청"| G
    S -->|"사건·담당 업무"| W
    S -->|"정책·감사·KPI"| A
    G -->|"수락·확인 결과"| S
    W -->|"수락·조치 결과"| S
```

실제 사람과 센서를 연결하지 않습니다. 컨텍스트의 대상자·보호자·담당자는 가상 데이터와 데모 역할로 표현합니다.

## 3. 컨테이너 구성

```mermaid
flowchart TB
    subgraph Client["사용자 화면"]
        UI["React·TypeScript 대시보드"]
    end

    subgraph Backend["로컬 프로토타입 백엔드"]
        API["FastAPI"]
        SIM["가상 센서 시뮬레이터·스트리머"]
        RISK["위험 판정·개인 패턴"]
        MON["자동 평가 실행기"]
        ESC["연락·자동 승계 엔진"]
        KPI["운영 KPI 집계"]
        REPO["SQLite Repository"]
        DB[("SQLite")]
    end

    subgraph Hosting["포트폴리오 배포"]
        SITE["Cloudflare Workers 호환 vinext 사이트"]
        VIRTUAL["재현 가능한 화면 내 가상 데이터"]
    end

    SIM --> API
    API --> RISK
    API --> MON
    API --> ESC
    API --> KPI
    RISK --> REPO
    MON --> REPO
    ESC --> REPO
    KPI --> REPO
    REPO --> DB
    UI -. "NEXT_PUBLIC_API_BASE_URL 설정 시" .-> API
    SITE --> VIRTUAL
```

### 배포 방식의 차이

| 실행 방식 | 데이터 | 목적 |
|---|---|---|
| 배포 사이트 | 브라우저에서 재현하는 가상 데이터 | 별도 서버 없이 포트폴리오 시연 |
| 로컬 대시보드 + FastAPI | SQLite에 저장된 API 데이터 | 전체 백엔드 흐름과 권한 검증 |
| CLI 시뮬레이터 | seed 기반 이벤트·JSONL | 동일 시나리오 반복 테스트 |

## 4. 핵심 데이터 흐름

### 4.1 생활 신호 수집과 판정

```mermaid
sequenceDiagram
    participant Sim as 가상 센서
    participant API as FastAPI
    participant Consent as 동의 저장소
    participant DB as SQLite
    participant Risk as 위험 판정

    Sim->>API: POST /events
    API->>DB: 동일 event_id 확인
    alt 이미 저장된 동일 이벤트
        DB-->>API: 기존 이벤트 반환
        API-->>Sim: 202 created=false
    else 신규 이벤트
        API->>Consent: ACTIVE 여부 확인
        alt PAUSED 또는 WITHDRAWN
            Consent-->>API: 수집 비활성
            API->>DB: 거부 감사 로그 저장
            API-->>Sim: 409 CONSENT_INACTIVE
        else ACTIVE
            API->>DB: 이벤트 저장
            API-->>Sim: 202 created=true
        end
    end
    API->>Risk: 최근 이벤트·외출·기기 상태 평가
    Risk-->>API: 상태·이유·다음 조치
```

### 4.2 본인 확인과 자동 승계

```mermaid
sequenceDiagram
    participant M as 자동 평가
    participant S as AI 스피커
    participant E as 승계 엔진
    participant G as 보호자
    participant W as 사회복지사
    participant A as 관리자

    M->>S: 1차 안전 확인
    S-->>M: 무응답
    M->>S: 2차 안전 확인
    S-->>M: 무응답
    M->>E: 사건 승계 시작
    E->>G: 1순위 SMS 기록
    alt 제한시간 내 수락
        G-->>E: 확인 업무 수락
    else 미수락
        E->>W: 2순위 PUSH 기록
        alt 제한시간 내 수락
            W-->>E: 확인 업무 수락
        else 미수락
            E->>A: 3순위 PUSH 기록
        end
    end
```

## 5. 저장 구조

```mermaid
erDiagram
    RESIDENTS ||--o{ EVENTS : receives
    RESIDENTS ||--o{ INCIDENTS : has
    RESIDENTS ||--|| RESIDENT_CONSENTS : controls
    RESIDENTS ||--o{ CONSENT_HISTORY : changes
    INCIDENTS ||--o{ INCIDENT_RESPONSES : records
    INCIDENTS ||--o{ NOTIFICATION_LOGS : creates
    INCIDENTS ||--o{ ESCALATION_ATTEMPTS : escalates
    ESCALATION_POLICIES ||--o{ ESCALATION_CONTACTS : orders
    ESCALATION_POLICIES ||--o{ ESCALATION_ATTEMPTS : applies
    MONITORING_RUNS ||--o{ MONITORING_RESULTS : contains
```

감사 로그는 사용자·역할·작업·리소스·허용 여부·시각을 독립적으로 저장합니다. 운영 KPI는 원본 사건과 응답, 승계 기록을 조회 시 집계하며 별도 성과 테이블을 만들지 않습니다.

## 6. 모듈 책임

| 모듈 | 책임 |
|---|---|
| `simulator.py` | 정상·무활동·기기 장애 시나리오 생성 |
| `streamer.py` | 실행 중인 API에 시간 간격을 두고 이벤트 전송 |
| `risk.py` | 외출·기기 상태·무활동 임계값 기반 판정 |
| `patterns.py` | 과거 활동 간격에서 개인별 보조 기준 계산 |
| `monitoring.py` | 담당 범위 일괄 평가와 중복 없는 사건 생성 |
| `escalation.py` | 1순위 연락 시작과 기한 경과 다음 순서 승계 |
| `analytics.py` | 기간·담당 범위별 운영 KPI 계산 |
| `repository.py` | SQLite 스키마와 트랜잭션·조회 캡슐화 |
| `api/app.py` | 인증, 권한, 요청 흐름과 감사 기록 조정 |
| `dashboard/app/page.tsx` | 배포 데모 및 FastAPI 연결 대시보드 |

## 7. 신뢰성과 데이터 일관성

- 이벤트 ID를 기본키로 사용해 같은 이벤트의 중복 저장을 막습니다.
- 같은 이벤트 ID에 다른 내용이 오면 `409 Conflict`로 거부합니다.
- 대상자별 열린 사건을 재사용해 반복 평가가 중복 사건을 만들지 않습니다.
- 자동 승계 단계는 사건·순서 조합을 유일하게 유지합니다.
- 미수락 연락은 부분 인덱스로 기한이 지난 항목만 조회합니다.
- KPI 쿼리는 대상자와 시각 복합 인덱스를 사용합니다.
- 모든 외부 연락은 실제 전송이 아닌 `notification_logs` 기록입니다.

## 8. 보안·개인정보 경계

```mermaid
flowchart LR
    U["데모 사용자"] --> AUTH["Bearer 데모 토큰"]
    AUTH --> ROLE["역할 권한 확인"]
    ROLE --> SCOPE["대상자 담당 범위 확인"]
    SCOPE --> ACTION["조회·변경 수행"]
    ACTION --> AUDIT["감사 로그"]
```

- 화면에서 숨기는 것과 별개로 API에서 권한과 대상자 범위를 다시 확인합니다.
- 보호자는 연결된 한 대상자만 접근하고 기관 운영 KPI는 볼 수 없습니다.
- 영상과 상시 음성 원본을 저장하지 않습니다.
- 동의 비활성 상태에서는 수집 진입점에서 신규 이벤트를 거부합니다.
- 현재 토큰은 설계 시연용입니다. 운영에서는 OIDC/OAuth, MFA, 토큰 만료·회수, 암호화 키 관리가 필요합니다.

## 9. 운영 환경으로 확장할 때

1. SQLite를 운영 관계형 DB와 마이그레이션 도구로 교체합니다.
2. API를 다중 인스턴스로 배포하고 자동 평가·승계를 작업 큐와 스케줄러로 분리합니다.
3. 센서·게이트웨이에 기기별 인증서와 재전송 서명을 적용합니다.
4. 문자·푸시 제공자의 전송 결과와 재시도·대체 채널을 상태로 저장합니다.
5. 실제 인증 제공자, MFA, 기관별 테넌트 경계를 적용합니다.
6. 관측성, 백업·복구, 장애 대응 목표와 개인정보 보존·삭제 작업을 추가합니다.

