# 안심결 대시보드

독거노인의 가상 생활 신호와 안전 확인 업무를 한 화면에서 관리하는 사회복지사용 웹 대시보드입니다.

## 주요 기능

- 관리 대상자의 정상·관찰·확인 필요·기기 장애 상태 요약
- 긴급 확인 대상 우선 노출
- 상태별 대상자 필터와 상세 선택
- 최근 생활 신호 타임라인
- 센서·게이트웨이·AI 스피커 연결 상태
- 보호자 연락망 및 권장 다음 조치
- 확인 업무 담당 수락 시뮬레이션
- 데스크톱·태블릿·모바일 반응형 화면

현재 화면의 이름, 연락처, 생활 신호는 모두 포트폴리오 시연용 가상 데이터입니다.

## 실행

```bash
npm install
npm run dev
```

브라우저에서 `http://localhost:3000`을 엽니다.

## 검증

```bash
npm run build
node --test tests/rendered-html.test.mjs
```

## 기술 구성

- React 19
- TypeScript
- vinext / Vite
- Cloudflare Workers 호환 빌드

백엔드 API는 저장소 루트의 `senior_care/api`에 있습니다. 현재 대시보드는 가상 데모 데이터를 사용하며, 다음 단계에서 FastAPI의 대상자 현황 API와 연결할 예정입니다.
