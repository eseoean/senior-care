"use client";

import { useEffect, useMemo, useRef, useState } from "react";

type Status = "긴급 확인" | "확인 필요" | "관찰" | "정상" | "기기 점검";

type Resident = {
  id: string;
  name: string;
  age: number;
  area: string;
  status: Status;
  statusKey: "urgent" | "check" | "observe" | "normal" | "device";
  inactive: string;
  lastSignal: string;
  lastSignalAt: string;
  reason: string;
  nextAction: string;
  contact: string;
  devices: { name: string; state: string; tone: "good" | "warn" }[];
  timeline: { time: string; label: string; detail: string; tone: string }[];
};

const residents: Resident[] = [
  {
    id: "resident-001",
    name: "김영자",
    age: 79,
    area: "성북구 길음동",
    status: "긴급 확인",
    statusKey: "urgent",
    inactive: "4시간 20분",
    lastSignal: "냉장고 문 열림",
    lastSignalAt: "오전 8:12",
    reason: "AI 스피커 2회 호출에도 응답이 없습니다.",
    nextAction: "보호자에게 전화 후 미응답 시 현장 확인이 필요합니다.",
    contact: "보호자 박○○ · 010-****-2048",
    devices: [
      { name: "홈 게이트웨이", state: "정상", tone: "good" },
      { name: "냉장고 센서", state: "정상", tone: "good" },
      { name: "거실 움직임", state: "정상", tone: "good" },
      { name: "AI 스피커", state: "미응답", tone: "warn" },
    ],
    timeline: [
      { time: "12:20", label: "담당자 확인 필요", detail: "AI 스피커 확인 2회 실패", tone: "urgent" },
      { time: "12:10", label: "AI 스피커 호출", detail: "두 번째 안내 · 무응답", tone: "warn" },
      { time: "12:00", label: "AI 스피커 호출", detail: "첫 번째 안내 · 무응답", tone: "warn" },
      { time: "08:12", label: "냉장고 문 열림", detail: "마지막 생활 신호", tone: "signal" },
      { time: "07:46", label: "거실 전등 켜짐", detail: "일상 활동", tone: "signal" },
    ],
  },
  {
    id: "resident-002",
    name: "이춘배",
    age: 82,
    area: "성북구 정릉동",
    status: "확인 필요",
    statusKey: "check",
    inactive: "3시간 45분",
    lastSignal: "거실 움직임",
    lastSignalAt: "오전 8:47",
    reason: "평소보다 활동 시작이 1시간 30분 늦습니다.",
    nextAction: "오후 1시까지 추가 신호가 없으면 본인 확인을 시작합니다.",
    contact: "보호자 이○○ · 010-****-1182",
    devices: [
      { name: "홈 게이트웨이", state: "정상", tone: "good" },
      { name: "현관문 센서", state: "정상", tone: "good" },
      { name: "거실 움직임", state: "정상", tone: "good" },
      { name: "AI 스피커", state: "대기", tone: "good" },
    ],
    timeline: [
      { time: "12:15", label: "확인 기준 접근", detail: "무활동 3시간 28분", tone: "warn" },
      { time: "08:47", label: "거실 움직임", detail: "마지막 생활 신호", tone: "signal" },
      { time: "08:32", label: "TV 켜짐", detail: "일상 활동", tone: "signal" },
    ],
  },
  {
    id: "resident-003",
    name: "박순희",
    age: 76,
    area: "성북구 장위동",
    status: "기기 점검",
    statusKey: "device",
    inactive: "판정 불가",
    lastSignal: "게이트웨이 연결 끊김",
    lastSignalAt: "오전 11:42",
    reason: "홈 게이트웨이가 38분 동안 연결되지 않았습니다.",
    nextAction: "안전 확인과 기기 연결 점검을 분리해 진행합니다.",
    contact: "보호자 최○○ · 010-****-7721",
    devices: [
      { name: "홈 게이트웨이", state: "연결 끊김", tone: "warn" },
      { name: "냉장고 센서", state: "확인 불가", tone: "warn" },
      { name: "거실 움직임", state: "확인 불가", tone: "warn" },
      { name: "AI 스피커", state: "확인 불가", tone: "warn" },
    ],
    timeline: [
      { time: "12:12", label: "기기 점검 필요", detail: "30분 이상 통신 단절", tone: "device" },
      { time: "11:42", label: "게이트웨이 연결 끊김", detail: "마지막 하트비트", tone: "device" },
      { time: "11:05", label: "현관문 닫힘", detail: "최근 생활 신호", tone: "signal" },
    ],
  },
  {
    id: "resident-004",
    name: "정복자",
    age: 74,
    area: "성북구 종암동",
    status: "관찰",
    statusKey: "observe",
    inactive: "2시간 18분",
    lastSignal: "TV 꺼짐",
    lastSignalAt: "오전 10:02",
    reason: "평소 활동 범위보다 신호가 조금 적습니다.",
    nextAction: "추가 생활 신호를 관찰합니다.",
    contact: "보호자 정○○ · 010-****-3901",
    devices: [
      { name: "홈 게이트웨이", state: "정상", tone: "good" },
      { name: "TV 스마트 플러그", state: "정상", tone: "good" },
      { name: "주방 전등", state: "정상", tone: "good" },
      { name: "AI 스피커", state: "대기", tone: "good" },
    ],
    timeline: [
      { time: "12:02", label: "관찰 시작", detail: "2시간 무활동 기준 도달", tone: "warn" },
      { time: "10:02", label: "TV 꺼짐", detail: "마지막 생활 신호", tone: "signal" },
      { time: "09:18", label: "냉장고 문 열림", detail: "일상 활동", tone: "signal" },
    ],
  },
  {
    id: "resident-005",
    name: "최상철",
    age: 81,
    area: "성북구 월곡동",
    status: "정상",
    statusKey: "normal",
    inactive: "12분",
    lastSignal: "거실 움직임",
    lastSignalAt: "오후 12:08",
    reason: "최근 생활 신호가 정상적으로 확인되었습니다.",
    nextAction: "현재 상태를 유지합니다.",
    contact: "보호자 최○○ · 010-****-8830",
    devices: [
      { name: "홈 게이트웨이", state: "정상", tone: "good" },
      { name: "거실 움직임", state: "정상", tone: "good" },
      { name: "냉장고 센서", state: "정상", tone: "good" },
      { name: "AI 스피커", state: "대기", tone: "good" },
    ],
    timeline: [
      { time: "12:08", label: "거실 움직임", detail: "최근 생활 신호", tone: "signal" },
      { time: "11:34", label: "냉장고 문 열림", detail: "일상 활동", tone: "signal" },
      { time: "10:55", label: "현관문 닫힘", detail: "귀가 추정", tone: "signal" },
    ],
  },
  {
    id: "resident-006",
    name: "한미숙",
    age: 78,
    area: "성북구 석관동",
    status: "정상",
    statusKey: "normal",
    inactive: "24분",
    lastSignal: "주방 전등 켜짐",
    lastSignalAt: "오전 11:56",
    reason: "최근 생활 신호가 정상적으로 확인되었습니다.",
    nextAction: "현재 상태를 유지합니다.",
    contact: "보호자 한○○ · 010-****-4420",
    devices: [
      { name: "홈 게이트웨이", state: "정상", tone: "good" },
      { name: "주방 전등", state: "정상", tone: "good" },
      { name: "현관문 센서", state: "정상", tone: "good" },
      { name: "AI 스피커", state: "대기", tone: "good" },
    ],
    timeline: [
      { time: "11:56", label: "주방 전등 켜짐", detail: "최근 생활 신호", tone: "signal" },
      { time: "11:28", label: "냉장고 문 열림", detail: "일상 활동", tone: "signal" },
      { time: "09:40", label: "거실 움직임", detail: "일상 활동", tone: "signal" },
    ],
  },
];

const filters = [
  { key: "all", label: "전체" },
  { key: "attention", label: "확인 필요" },
  { key: "observe", label: "관찰" },
  { key: "normal", label: "정상" },
];

type LiveEvent = {
  id: string;
  time: string;
  residentId: string;
  resident: string;
  signal: string;
  device: string;
  tone: "normal" | "watch" | "urgent";
};

type Scenario = "normal" | "watch" | "emergency";

const eventLabels: Record<string, { signal: string; device: string }> = {
  REFRIGERATOR_DOOR_OPEN: { signal: "냉장고 문 열림", device: "냉장고 센서" },
  LIGHT_ON: { signal: "전등 켜짐", device: "스마트 스위치" },
  FRONT_DOOR_OPEN: { signal: "현관문 열림", device: "현관문 센서" },
  MOTION_DETECTED: { signal: "실내 움직임", device: "움직임 센서" },
  TV_ON: { signal: "TV 켜짐", device: "스마트 플러그" },
  GATEWAY_HEARTBEAT: { signal: "게이트웨이 연결", device: "홈 게이트웨이" },
};

const eventTemplates = [
  { residentId: "resident-005", signal: "거실 움직임", device: "움직임 센서", tone: "normal" as const },
  { residentId: "resident-006", signal: "냉장고 문 열림", device: "냉장고 센서", tone: "normal" as const },
  { residentId: "resident-002", signal: "TV 켜짐", device: "스마트 플러그", tone: "normal" as const },
  { residentId: "resident-004", signal: "주방 전등 켜짐", device: "스마트 스위치", tone: "normal" as const },
  { residentId: "resident-003", signal: "게이트웨이 지연", device: "홈 게이트웨이", tone: "watch" as const },
  { residentId: "resident-002", signal: "활동 기준시간 접근", device: "판정 엔진", tone: "watch" as const },
  { residentId: "resident-001", signal: "AI 스피커 무응답", device: "AI 스피커", tone: "urgent" as const },
];

const initialLiveEvents: LiveEvent[] = [
  { id: "live-1", time: "12:20:18", residentId: "resident-005", resident: "최상철", signal: "거실 움직임", device: "움직임 센서", tone: "normal" },
  { id: "live-2", time: "12:20:11", residentId: "resident-001", resident: "김영자", signal: "AI 스피커 무응답", device: "AI 스피커", tone: "urgent" },
  { id: "live-3", time: "12:19:54", residentId: "resident-006", resident: "한미숙", signal: "냉장고 문 열림", device: "냉장고 센서", tone: "normal" },
  { id: "live-4", time: "12:19:42", residentId: "resident-003", resident: "박순희", signal: "게이트웨이 지연", device: "홈 게이트웨이", tone: "watch" },
  { id: "live-5", time: "12:19:31", residentId: "resident-004", resident: "정복자", signal: "주방 전등 켜짐", device: "스마트 스위치", tone: "normal" },
];

const initialSignalHistory = [36, 48, 42, 56, 62, 51, 44, 70, 58, 64, 76, 68, 82, 73, 88, 79, 92, 84];

const workflowSteps = [
  { label: "무신호 감지", detail: "생활 신호 4시간 초과", channel: "판정 엔진" },
  { label: "AI 스피커 1차 확인", detail: "응답 대기 후 재확인", channel: "음성" },
  { label: "AI 스피커 2차 확인", detail: "미응답으로 승계", channel: "음성" },
  { label: "보호자·담당자 알림", detail: "가상 SMS · 앱 알림 기록", channel: "알림" },
  { label: "사회복지사 업무 수락", detail: "서지현 담당자 배정", channel: "업무" },
  { label: "안전 확인 완료", detail: "처리 이력 보존", channel: "완료" },
];

type PatternProfile = {
  status: "within" | "deviation" | "insufficient";
  confidence: string;
  sampleDays: number;
  firstActivity: string;
  lastActivity: string;
  dailySignals: number;
  typicalGap: number;
  observeAfter: number;
  currentInactive: number;
  deviation: number;
  insight: string;
  weekdaySignals: number[];
};

const patternProfiles: Record<string, PatternProfile> = {
  "resident-001": { status: "deviation", confidence: "높음", sampleDays: 21, firstActivity: "07:42", lastActivity: "21:15", dailySignals: 18, typicalGap: 65, observeAfter: 130, currentInactive: 260, deviation: 130, insight: "평소 활동 간격보다 2시간 10분 늦어 안전 확인이 필요합니다.", weekdaySignals: [17, 19, 18, 20, 16, 18, 17] },
  "resident-002": { status: "deviation", confidence: "높음", sampleDays: 18, firstActivity: "07:18", lastActivity: "20:48", dailySignals: 15, typicalGap: 72, observeAfter: 144, currentInactive: 225, deviation: 81, insight: "평소 오전 활동 흐름보다 1시간 21분 지연되었습니다.", weekdaySignals: [14, 16, 15, 17, 15, 13, 16] },
  "resident-003": { status: "insufficient", confidence: "낮음", sampleDays: 2, firstActivity: "—", lastActivity: "—", dailySignals: 0, typicalGap: 0, observeAfter: 0, currentInactive: 0, deviation: 0, insight: "게이트웨이 단절로 학습 가능한 데이터가 부족합니다.", weekdaySignals: [0, 0, 4, 0, 0, 3, 0] },
  "resident-004": { status: "within", confidence: "중간", sampleDays: 11, firstActivity: "08:05", lastActivity: "22:02", dailySignals: 16, typicalGap: 74, observeAfter: 148, currentInactive: 138, deviation: 0, insight: "현재 무활동 시간은 개인별 평소 활동 범위 안에 있습니다.", weekdaySignals: [15, 17, 14, 18, 16, 15, 17] },
  "resident-005": { status: "within", confidence: "높음", sampleDays: 24, firstActivity: "06:54", lastActivity: "21:28", dailySignals: 21, typicalGap: 52, observeAfter: 104, currentInactive: 12, deviation: 0, insight: "최근 생활 신호 흐름이 평소 패턴과 일치합니다.", weekdaySignals: [21, 23, 20, 22, 19, 24, 21] },
  "resident-006": { status: "within", confidence: "높음", sampleDays: 20, firstActivity: "07:31", lastActivity: "20:56", dailySignals: 19, typicalGap: 58, observeAfter: 116, currentInactive: 24, deviation: 0, insight: "최근 생활 신호 흐름이 평소 패턴과 일치합니다.", weekdaySignals: [18, 20, 19, 21, 17, 20, 18] },
};

type DemoRole = "worker" | "guardian" | "admin";

type AuditEntry = {
  id: string;
  time: string;
  actorRole: DemoRole;
  actor: string;
  action: string;
  resource: string;
  outcome: "allowed" | "denied";
  detail: string;
};

type MonitoringRun = {
  id: string;
  time: string;
  actorRole: DemoRole;
  trigger: string;
  residents: number;
  normal: number;
  observe: number;
  checking: number;
  device: number;
  away: number;
  incidents: number;
};

type EscalationContact = {
  step: number;
  recipientRole: DemoRole;
  recipient: string;
  channel: "SMS" | "PUSH";
  status: "sent" | "expired" | "pending" | "acknowledged";
  time: string;
};

type ConsentStatus = "active" | "paused" | "withdrawn";

type ConsentHistory = {
  id: string;
  status: ConsentStatus;
  reason: string;
  changedBy: string;
  changedAt: string;
};

type ConsentRecord = {
  status: ConsentStatus;
  reason: string;
  changedBy: string;
  changedAt: string;
  history: ConsentHistory[];
};

type AnalyticsTrend = {
  date: string;
  events: number;
  incidents: number;
};

type AnalyticsSummary = {
  scope: string;
  residents: number;
  events: number;
  incidents: number;
  resolvedSafe: number;
  unresolved: number;
  resolutionRate: number;
  autoCheckRate: number;
  averageAckMinutes: number | null;
  handoffRate: number;
  collectionStopped: number;
  trend: AnalyticsTrend[];
};

const auditActionLabels: Record<string, string> = {
  DEMO_LOGIN: "데모 역할 로그인",
  READ_STATUS: "안전 상태 조회",
  READ_EVENTS: "생활 신호 조회",
  READ_PATTERN: "생활 패턴 조회",
  READ_INCIDENT_LIST: "확인 사건 조회",
  ACCESS_RESIDENT: "대상자 접근",
  SET_AWAY_SCHEDULE: "외출 일정 변경",
  RUN_EVALUATION: "안전 상태 평가",
  RUN_SPEAKER_CHECK: "AI 스피커 확인",
  RECORD_INCIDENT_RESPONSE: "사건 응답 기록",
  RUN_MONITORING: "자동 모니터링 실행",
  READ_MONITORING_RUNS: "자동 모니터링 이력 조회",
  UPDATE_ESCALATION_POLICY: "승계 정책 변경",
  PROCESS_ESCALATIONS: "만료 연락 자동 승계",
  ACKNOWLEDGE_ESCALATION: "연락 수락",
  READ_CONSENT: "수집 동의 조회",
  UPDATE_CONSENT: "수집 동의 변경",
  COLLECT_EVENT: "생활 신호 수집",
  READ_ANALYTICS: "운영 KPI 조회",
};

const roleProfiles: Record<DemoRole, {
  userId: string;
  name: string;
  shortName: string;
  roleLabel: string;
  region: string;
  residentIds: string[];
  canManageIncident: boolean;
  canRunMonitoring: boolean;
  canManagePolicy: boolean;
  canManageConsent: boolean;
  canReadAnalytics: boolean;
}> = {
  worker: { userId: "worker-seongbuk", name: "서지현 사회복지사", shortName: "서", roleLabel: "사회복지사", region: "성북구 2권역", residentIds: ["resident-001", "resident-002", "resident-003", "resident-004"], canManageIncident: true, canRunMonitoring: true, canManagePolicy: false, canManageConsent: true, canReadAnalytics: true },
  guardian: { userId: "guardian-park", name: "박은정 보호자", shortName: "박", roleLabel: "보호자", region: "김영자 님 연결 계정", residentIds: ["resident-001"], canManageIncident: false, canRunMonitoring: false, canManagePolicy: false, canManageConsent: true, canReadAnalytics: false },
  admin: { userId: "admin-demo", name: "안심결 운영관리자", shortName: "관", roleLabel: "관리자", region: "전체 권역", residentIds: residents.map((resident) => resident.id), canManageIncident: true, canRunMonitoring: true, canManagePolicy: true, canManageConsent: true, canReadAnalytics: true },
};

const initialAuditLogs: AuditEntry[] = [
  { id: "audit-1", time: "12:20:21", actorRole: "worker", actor: "서지현 사회복지사", action: "안전 상태 조회", resource: "김영자 님", outcome: "allowed", detail: "담당 권역 내 대상자" },
  { id: "audit-2", time: "12:19:58", actorRole: "guardian", actor: "박은정 보호자", action: "대상자 접근", resource: "이춘배 님", outcome: "denied", detail: "연결 가족 범위를 벗어난 요청" },
  { id: "audit-3", time: "12:18:42", actorRole: "admin", actor: "안심결 운영관리자", action: "확인 사건 조회", resource: "전체 권역", outcome: "allowed", detail: "운영 점검" },
  { id: "audit-4", time: "12:17:36", actorRole: "worker", actor: "서지현 사회복지사", action: "AI 스피커 확인", resource: "INC-DEMO-001", outcome: "allowed", detail: "1차 안전 확인 실행" },
  { id: "audit-5", time: "12:16:04", actorRole: "guardian", actor: "박은정 보호자", action: "외출 일정 변경", resource: "김영자 님", outcome: "denied", detail: "보호자 역할에는 변경 권한 없음" },
];

const initialMonitoringRuns: MonitoringRun[] = [
  { id: "run-demo-003", time: "12:20:00", actorRole: "worker", trigger: "5분 주기 시뮬레이션", residents: 4, normal: 0, observe: 2, checking: 1, device: 1, away: 0, incidents: 1 },
  { id: "run-demo-002", time: "12:15:00", actorRole: "worker", trigger: "5분 주기 시뮬레이션", residents: 4, normal: 1, observe: 2, checking: 0, device: 1, away: 0, incidents: 0 },
  { id: "run-demo-001", time: "12:10:00", actorRole: "admin", trigger: "관리자 수동 실행", residents: 6, normal: 3, observe: 1, checking: 1, device: 1, away: 0, incidents: 1 },
];

const initialEscalationContacts: EscalationContact[] = [
  { step: 1, recipientRole: "guardian", recipient: "1순위 보호자 · 박은정", channel: "SMS", status: "sent", time: "12:20" },
  { step: 2, recipientRole: "worker", recipient: "담당 사회복지사 · 서지현", channel: "PUSH", status: "pending", time: "대기" },
  { step: 3, recipientRole: "admin", recipient: "당직 운영관리자", channel: "PUSH", status: "pending", time: "대기" },
];

const initialConsents: Record<string, ConsentRecord> = Object.fromEntries(
  residents.map((resident) => [resident.id, {
    status: resident.id === "resident-004" ? "paused" : "active",
    reason: resident.id === "resident-004" ? "여행 기간 동안 생활 신호 수집 일시 중지" : "포트폴리오 가상 데이터 수집 동의",
    changedBy: resident.id === "resident-004" ? "서지현 사회복지사" : "안심결 운영관리자",
    changedAt: resident.id === "resident-004" ? "2026. 8. 9. 18:40" : "2026. 8. 1. 09:00",
    history: resident.id === "resident-004" ? [{
      id: "consent-demo-paused",
      status: "paused",
      reason: "여행 기간 동안 생활 신호 수집 일시 중지",
      changedBy: "서지현 사회복지사",
      changedAt: "2026. 8. 9. 18:40",
    }] : [],
  }]),
);

function createVirtualAnalytics(role: DemoRole, days: number): AnalyticsSummary | null {
  if (role === "guardian") return null;
  const scopeMultiplier = role === "admin" ? 1.55 : 1;
  const periodMultiplier = days / 30;
  const baseEvents = Math.round(1248 * scopeMultiplier * periodMultiplier);
  const baseIncidents = Math.max(1, Math.round(18 * scopeMultiplier * periodMultiplier));
  const trendDays = Math.min(days, 14);
  const trend = Array.from({ length: trendDays }, (_, index) => {
    const dayOffset = trendDays - index - 1;
    const date = new Date(Date.UTC(2026, 7, 10 - dayOffset));
    return {
      date: date.toISOString().slice(0, 10),
      events: Math.round((34 + ((index * 11 + days) % 22)) * scopeMultiplier),
      incidents: (index * 3 + days) % 4 === 0 ? 2 : (index + days) % 3 === 0 ? 1 : 0,
    };
  });
  return {
    scope: role === "admin" ? "전체 권역" : "성북구 2권역",
    residents: role === "admin" ? 6 : 4,
    events: baseEvents,
    incidents: baseIncidents,
    resolvedSafe: Math.round(baseIncidents * 0.78),
    unresolved: role === "admin" ? 3 : 2,
    resolutionRate: 77.8,
    autoCheckRate: 55.6,
    averageAckMinutes: role === "admin" ? 7.8 : 6.4,
    handoffRate: role === "admin" ? 18.2 : 14.3,
    collectionStopped: role === "admin" ? 2 : 1,
    trend,
  };
}

export default function Home() {
  const [demoRole, setDemoRole] = useState<DemoRole>("worker");
  const [filter, setFilter] = useState("all");
  const [selectedId, setSelectedId] = useState(residents[0].id);
  const [acknowledged, setAcknowledged] = useState<string[]>([]);
  const [isLive, setIsLive] = useState(true);
  const [scenario, setScenario] = useState<Scenario>("normal");
  const [liveEvents, setLiveEvents] = useState<LiveEvent[]>(initialLiveEvents);
  const [signalHistory, setSignalHistory] = useState(initialSignalHistory);
  const [receivedCount, setReceivedCount] = useState(37);
  const [lastUpdate, setLastUpdate] = useState("12:20:18");
  const [workflowStage, setWorkflowStage] = useState(0);
  const [workflowNote, setWorkflowNote] = useState("무신호 기준을 넘어 안전 확인 사건이 생성되었습니다.");
  const [apiPattern, setApiPattern] = useState<PatternProfile | null>(null);
  const [apiToken, setApiToken] = useState<string | null>(null);
  const [auditLogs, setAuditLogs] = useState<AuditEntry[]>(initialAuditLogs);
  const [monitoringRuns, setMonitoringRuns] = useState<MonitoringRun[]>(initialMonitoringRuns);
  const [monitoringBusy, setMonitoringBusy] = useState(false);
  const [escalationTimeout, setEscalationTimeout] = useState(15);
  const [escalationContacts, setEscalationContacts] = useState<EscalationContact[]>(initialEscalationContacts);
  const [policySaved, setPolicySaved] = useState(false);
  const [consents, setConsents] = useState<Record<string, ConsentRecord>>(initialConsents);
  const [consentBusy, setConsentBusy] = useState(false);
  const [analyticsDays, setAnalyticsDays] = useState(30);
  const [analyticsSummary, setAnalyticsSummary] = useState<AnalyticsSummary | null>(() => createVirtualAnalytics("worker", 30));
  const eventSequence = useRef(0);
  const lastApiReceivedAt = useRef<string | null>(null);
  const apiBaseUrl = process.env.NEXT_PUBLIC_API_BASE_URL?.replace(/\/$/, "");

  const access = roleProfiles[demoRole];
  const scopedResidents = useMemo(
    () => residents.filter((resident) => access.residentIds.includes(resident.id)),
    [access.residentIds],
  );
  const filteredResidents = useMemo(() => {
    if (filter === "all") return scopedResidents;
    if (filter === "attention") {
      return scopedResidents.filter((resident) =>
        ["urgent", "check", "device"].includes(resident.statusKey),
      );
    }
    return scopedResidents.filter((resident) => resident.statusKey === filter);
  }, [filter, scopedResidents]);

  const selected =
    scopedResidents.find((resident) => resident.id === selectedId) ?? scopedResidents[0];
  const isAcknowledged = acknowledged.includes(selected.id);
  const pattern = apiPattern ?? patternProfiles[selected.id];
  const visibleLiveEvents = liveEvents.filter((event) =>
    access.residentIds.includes(event.residentId),
  );
  const urgentCount = scopedResidents.filter((resident) => resident.statusKey === "urgent").length;
  const attentionCount = scopedResidents.filter((resident) => ["check", "observe", "device"].includes(resident.statusKey)).length;
  const normalCount = scopedResidents.filter((resident) => resident.statusKey === "normal").length;
  const visibleAuditLogs = demoRole === "admin"
    ? auditLogs
    : auditLogs.filter((log) => log.actorRole === demoRole);
  const deniedAuditCount = visibleAuditLogs.filter((log) => log.outcome === "denied").length;
  const visibleMonitoringRuns = demoRole === "admin"
    ? monitoringRuns
    : monitoringRuns.filter((run) => run.actorRole === demoRole);
  const latestMonitoringRun = visibleMonitoringRuns[0];
  const activeEscalation = escalationContacts.find((contact) => contact.status === "sent");
  const selectedConsent = consents[selected.id] ?? initialConsents[selected.id];
  const analyticsMaxEvents = Math.max(1, ...(analyticsSummary?.trend.map((item) => item.events) ?? [1]));
  const canAcknowledgeEscalation = Boolean(
    activeEscalation
    && (demoRole === "admin" || activeEscalation.recipientRole === demoRole),
  );

  useEffect(() => {
    if (!access.residentIds.includes(selectedId)) {
      setSelectedId(access.residentIds[0]);
    }
  }, [access.residentIds, selectedId]);

  useEffect(() => {
    setApiToken(null);
    if (!apiBaseUrl) return;

    async function loginDemoRole() {
      try {
        const response = await fetch(`${apiBaseUrl}/auth/demo-login`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ user_id: access.userId }),
        });
        if (!response.ok) return;
        const payload = await response.json() as { token: string };
        setApiToken(payload.token);
      } catch {
        // API 미연결 상태에서는 화면 내 가상 권한만 적용합니다.
      }
    }

    void loginDemoRole();
  }, [access.userId, apiBaseUrl]);

  useEffect(() => {
    if (!isLive) return;

    function addEvent(event: LiveEvent) {
      setLiveEvents((current) => [event, ...current].slice(0, 7));
      setSignalHistory((current) => [
        ...current.slice(1),
        Math.min(98, 42 + ((eventSequence.current * 17) % 52)),
      ]);
      setReceivedCount((current) => current + 1);
      setLastUpdate(event.time);
    }

    async function pollApi() {
      if (!apiBaseUrl) return;
      const query = new URLSearchParams({ limit: "20" });
      if (lastApiReceivedAt.current) query.set("after", lastApiReceivedAt.current);
      try {
        const response = await fetch(`${apiBaseUrl}/events?${query.toString()}`, {
          headers: apiToken ? { Authorization: `Bearer ${apiToken}` } : {},
        });
        if (!response.ok) return;
        const payload = await response.json() as {
          events: Array<{
            event_id: string;
            resident_id: string;
            event_type: string;
            received_at: string;
          }>;
        };
        const ordered = [...payload.events].reverse();
        ordered.forEach((item) => {
          const resident = residents.find((entry) => entry.id === item.resident_id);
          const label = eventLabels[item.event_type] ?? {
            signal: item.event_type,
            device: "연결 기기",
          };
          const receivedAt = new Date(item.received_at);
          addEvent({
            id: item.event_id,
            time: receivedAt.toLocaleTimeString("ko-KR", { hour12: false }),
            residentId: item.resident_id,
            resident: resident?.name ?? item.resident_id,
            signal: label.signal,
            device: label.device,
            tone: "normal",
          });
          lastApiReceivedAt.current = item.received_at;
        });
      } catch {
        // API가 연결되지 않으면 마지막 화면을 유지하고 다음 주기에 다시 시도합니다.
      }
    }

    function emitVirtualEvent() {
      const available = eventTemplates.filter((event) => {
        if (!access.residentIds.includes(event.residentId)) return false;
        if (consents[event.residentId]?.status !== "active") return false;
        if (scenario === "normal") return event.tone === "normal";
        if (scenario === "watch") return event.tone !== "urgent";
        return true;
      });
      if (available.length === 0) return;
      const template = available[eventSequence.current % available.length];
      const resident = residents.find((entry) => entry.id === template.residentId);
      const now = new Date();
      eventSequence.current += 1;
      addEvent({
        id: `virtual-${now.getTime()}-${eventSequence.current}`,
        time: now.toLocaleTimeString("ko-KR", { hour12: false }),
        residentId: template.residentId,
        resident: resident?.name ?? template.residentId,
        signal: template.signal,
        device: template.device,
        tone: template.tone,
      });
    }

    if (apiBaseUrl) {
      void pollApi();
      const interval = window.setInterval(() => void pollApi(), 2000);
      return () => window.clearInterval(interval);
    }

    const interval = window.setInterval(emitVirtualEvent, 2400);
    return () => window.clearInterval(interval);
  }, [access.residentIds, apiBaseUrl, apiToken, consents, isLive, scenario]);

  useEffect(() => {
    setApiPattern(null);
    if (!apiBaseUrl) return;

    async function loadPattern() {
      try {
        if (!apiToken) return;
        const response = await fetch(`${apiBaseUrl}/residents/${selectedId}/pattern`, {
          headers: { Authorization: `Bearer ${apiToken}` },
        });
        if (!response.ok) return;
        const payload = await response.json() as {
          status: "INSUFFICIENT_DATA" | "WITHIN_PATTERN" | "DEVIATION";
          confidence: "INSUFFICIENT" | "LOW" | "MEDIUM" | "HIGH";
          sample_days: number;
          typical_first_activity: string | null;
          typical_last_activity: string | null;
          median_daily_signals: number | null;
          typical_gap_minutes: number | null;
          personalized_observe_after_minutes: number | null;
          current_inactive_minutes: number | null;
          deviation_minutes: number | null;
          insight: string;
        };
        const fallback = patternProfiles[selectedId];
        setApiPattern({
          status: payload.status === "DEVIATION" ? "deviation" : payload.status === "WITHIN_PATTERN" ? "within" : "insufficient",
          confidence: payload.confidence === "HIGH" ? "높음" : payload.confidence === "MEDIUM" ? "중간" : "낮음",
          sampleDays: payload.sample_days,
          firstActivity: payload.typical_first_activity ?? "—",
          lastActivity: payload.typical_last_activity ?? "—",
          dailySignals: payload.median_daily_signals ?? 0,
          typicalGap: payload.typical_gap_minutes ?? 0,
          observeAfter: payload.personalized_observe_after_minutes ?? 0,
          currentInactive: payload.current_inactive_minutes ?? 0,
          deviation: payload.deviation_minutes ?? 0,
          insight: payload.insight,
          weekdaySignals: fallback.weekdaySignals,
        });
      } catch {
        // API 연결이 끊기면 포트폴리오용 가상 기준선을 유지합니다.
      }
    }

    void loadPattern();
  }, [apiBaseUrl, apiToken, selectedId]);

  useEffect(() => {
    if (!apiBaseUrl || !apiToken) return;

    async function loadConsent() {
      try {
        const response = await fetch(`${apiBaseUrl}/residents/${selectedId}/consent`, {
          headers: { Authorization: `Bearer ${apiToken}` },
        });
        if (!response.ok) return;
        const payload = await response.json() as {
          status: "ACTIVE" | "PAUSED" | "WITHDRAWN";
          reason: string;
          changed_by: string;
          changed_at: string;
          history: Array<{
            consent_id: string;
            status: "ACTIVE" | "PAUSED" | "WITHDRAWN";
            reason: string;
            changed_by: string;
            changed_at: string;
          }>;
        };
        const roleName: Record<string, string> = {
          "worker-seongbuk": "서지현 사회복지사",
          "guardian-park": "박은정 보호자",
          "admin-demo": "안심결 운영관리자",
          system: "시스템",
        };
        setConsents((current) => ({
          ...current,
          [selectedId]: {
            status: payload.status.toLowerCase() as ConsentStatus,
            reason: payload.reason,
            changedBy: roleName[payload.changed_by] ?? payload.changed_by,
            changedAt: new Date(payload.changed_at).toLocaleString("ko-KR", { hour12: false }),
            history: payload.history.map((item) => ({
              id: item.consent_id,
              status: item.status.toLowerCase() as ConsentStatus,
              reason: item.reason,
              changedBy: roleName[item.changed_by] ?? item.changed_by,
              changedAt: new Date(item.changed_at).toLocaleString("ko-KR", { hour12: false }),
            })),
          },
        }));
      } catch {
        // API 미연결 시 포트폴리오용 가상 동의 이력을 유지합니다.
      }
    }

    void loadConsent();
  }, [apiBaseUrl, apiToken, selectedId]);

  useEffect(() => {
    if (!apiBaseUrl || !apiToken) return;

    async function loadAuditLogs() {
      try {
        const response = await fetch(`${apiBaseUrl}/audit-logs?limit=30`, {
          headers: { Authorization: `Bearer ${apiToken}` },
        });
        if (!response.ok) return;
        const payload = await response.json() as {
          logs: Array<{
            audit_id: string;
            actor_role: "SOCIAL_WORKER" | "GUARDIAN" | "ADMIN";
            action: string;
            resource_type: string;
            resource_id: string;
            outcome: "ALLOWED" | "DENIED";
            detail: string | null;
            created_at: string;
          }>;
        };
        const roleMap: Record<string, DemoRole> = {
          SOCIAL_WORKER: "worker",
          GUARDIAN: "guardian",
          ADMIN: "admin",
        };
        setAuditLogs(payload.logs.map((log) => {
          const actorRole = roleMap[log.actor_role] ?? "worker";
          return {
            id: log.audit_id,
            time: new Date(log.created_at).toLocaleTimeString("ko-KR", { hour12: false }),
            actorRole,
            actor: roleProfiles[actorRole].name,
            action: auditActionLabels[log.action] ?? log.action,
            resource: `${log.resource_type} · ${log.resource_id}`,
            outcome: log.outcome === "DENIED" ? "denied" : "allowed",
            detail: log.detail ?? "기록된 세부 내용 없음",
          };
        }));
      } catch {
        // API 미연결 시 역할별 가상 감사 기록을 유지합니다.
      }
    }

    void loadAuditLogs();
    const interval = window.setInterval(() => void loadAuditLogs(), 5000);
    return () => window.clearInterval(interval);
  }, [apiBaseUrl, apiToken]);

  useEffect(() => {
    if (!apiBaseUrl || !apiToken || !access.canRunMonitoring) return;

    async function loadMonitoringRuns() {
      try {
        const response = await fetch(`${apiBaseUrl}/monitoring/runs?limit=6`, {
          headers: { Authorization: `Bearer ${apiToken}` },
        });
        if (!response.ok) return;
        const payload = await response.json() as {
          runs: Array<{
            run_id: string;
            triggered_by: string;
            trigger_type: string;
            evaluated_at: string;
            resident_count: number;
            normal_count: number;
            observing_count: number;
            checking_count: number;
            device_check_count: number;
            away_count: number;
            incidents_created: number;
          }>;
        };
        setMonitoringRuns(payload.runs.map((run) => ({
          id: run.run_id,
          time: new Date(run.evaluated_at).toLocaleTimeString("ko-KR", { hour12: false }),
          actorRole: run.triggered_by === "admin-demo" || run.triggered_by === "system-monitor" ? "admin" : "worker",
          trigger: run.trigger_type === "MANUAL_API" ? "대시보드 수동 실행" : "자동 실행",
          residents: run.resident_count,
          normal: run.normal_count,
          observe: run.observing_count,
          checking: run.checking_count,
          device: run.device_check_count,
          away: run.away_count,
          incidents: run.incidents_created,
        })));
      } catch {
        // API 미연결 시 자동 모니터링 시연 이력을 유지합니다.
      }
    }

    void loadMonitoringRuns();
  }, [access.canRunMonitoring, apiBaseUrl, apiToken]);

  useEffect(() => {
    if (!access.canReadAnalytics) {
      setAnalyticsSummary(null);
      return;
    }
    if (!apiBaseUrl || !apiToken) {
      setAnalyticsSummary(createVirtualAnalytics(demoRole, analyticsDays));
      return;
    }

    async function loadAnalytics() {
      try {
        const response = await fetch(`${apiBaseUrl}/analytics/summary?days=${analyticsDays}`, {
          headers: { Authorization: `Bearer ${apiToken}` },
        });
        if (!response.ok) return;
        const payload = await response.json() as {
          scope_label: string;
          residents_monitored: number;
          events_received: number;
          incidents_created: number;
          resolved_safe: number;
          unresolved_incidents: number;
          safety_resolution_rate: number;
          auto_check_success_rate: number;
          average_ack_minutes: number | null;
          escalation_handoff_rate: number;
          consent_collection_stopped: number;
          trend: Array<{ date: string; events_received: number; incidents_created: number }>;
        };
        setAnalyticsSummary({
          scope: payload.scope_label,
          residents: payload.residents_monitored,
          events: payload.events_received,
          incidents: payload.incidents_created,
          resolvedSafe: payload.resolved_safe,
          unresolved: payload.unresolved_incidents,
          resolutionRate: payload.safety_resolution_rate,
          autoCheckRate: payload.auto_check_success_rate,
          averageAckMinutes: payload.average_ack_minutes,
          handoffRate: payload.escalation_handoff_rate,
          collectionStopped: payload.consent_collection_stopped,
          trend: payload.trend.slice(-14).map((item) => ({
            date: item.date,
            events: item.events_received,
            incidents: item.incidents_created,
          })),
        });
      } catch {
        setAnalyticsSummary(createVirtualAnalytics(demoRole, analyticsDays));
      }
    }

    void loadAnalytics();
  }, [access.canReadAnalytics, analyticsDays, apiBaseUrl, apiToken, demoRole]);

  useEffect(() => {
    if (!apiBaseUrl || !apiToken || !access.canManageIncident) return;

    async function loadEscalationPolicy() {
      try {
        const response = await fetch(`${apiBaseUrl}/escalation-policy`, {
          headers: { Authorization: `Bearer ${apiToken}` },
        });
        if (!response.ok) return;
        const payload = await response.json() as {
          acknowledge_timeout_minutes: number;
        };
        setEscalationTimeout(payload.acknowledge_timeout_minutes);
      } catch {
        // API 미연결 시 기본 15분 승계 정책을 유지합니다.
      }
    }

    void loadEscalationPolicy();
  }, [access.canManageIncident, apiBaseUrl, apiToken]);

  function recordLocalAudit(action: string, resource: string, detail: string) {
    if (apiBaseUrl) return;
    const now = new Date();
    setAuditLogs((current) => [{
      id: `audit-local-${now.getTime()}`,
      time: now.toLocaleTimeString("ko-KR", { hour12: false }),
      actorRole: demoRole,
      actor: access.name,
      action,
      resource,
      outcome: "allowed",
      detail,
    }, ...current].slice(0, 30));
  }

  async function runMonitoringNow() {
    if (!access.canRunMonitoring || monitoringBusy) return;
    setMonitoringBusy(true);
    try {
      if (apiBaseUrl && apiToken) {
        const response = await fetch(`${apiBaseUrl}/monitoring/runs`, {
          method: "POST",
          headers: { Authorization: `Bearer ${apiToken}` },
        });
        if (!response.ok) return;
        const run = await response.json() as {
          run_id: string;
          evaluated_at: string;
          resident_count: number;
          normal_count: number;
          observing_count: number;
          checking_count: number;
          device_check_count: number;
          away_count: number;
          incidents_created: number;
        };
        setMonitoringRuns((current) => [{
          id: run.run_id,
          time: new Date(run.evaluated_at).toLocaleTimeString("ko-KR", { hour12: false }),
          actorRole: demoRole,
          trigger: "대시보드 수동 실행",
          residents: run.resident_count,
          normal: run.normal_count,
          observe: run.observing_count,
          checking: run.checking_count,
          device: run.device_check_count,
          away: run.away_count,
          incidents: run.incidents_created,
        }, ...current].slice(0, 8));
      } else {
        const now = new Date();
        const run: MonitoringRun = {
          id: `run-local-${now.getTime()}`,
          time: now.toLocaleTimeString("ko-KR", { hour12: false }),
          actorRole: demoRole,
          trigger: "포트폴리오 수동 시연",
          residents: scopedResidents.length,
          normal: normalCount,
          observe: scopedResidents.filter((resident) => ["check", "observe"].includes(resident.statusKey)).length,
          checking: urgentCount,
          device: scopedResidents.filter((resident) => resident.statusKey === "device").length,
          away: 0,
          incidents: urgentCount,
        };
        setMonitoringRuns((current) => [run, ...current].slice(0, 8));
        recordLocalAudit("자동 모니터링 실행", run.id, `대상자 ${run.residents}명 평가 · 사건 ${run.incidents}건 생성`);
      }
    } finally {
      setMonitoringBusy(false);
    }
  }

  async function saveEscalationPolicy() {
    if (!access.canManagePolicy) return;
    setPolicySaved(false);
    if (apiBaseUrl && apiToken) {
      try {
        const response = await fetch(`${apiBaseUrl}/escalation-policy`, {
          method: "POST",
          headers: {
            Authorization: `Bearer ${apiToken}`,
            "Content-Type": "application/json",
          },
          body: JSON.stringify({
            name: "성북구 기본 연락 정책",
            acknowledge_timeout_minutes: escalationTimeout,
            contacts: escalationContacts.map((contact) => ({
              step_order: contact.step,
              recipient_type: contact.recipientRole === "worker" ? "SOCIAL_WORKER" : contact.recipientRole.toUpperCase(),
              channel: contact.channel,
              label: contact.recipient,
            })),
          }),
        });
        if (!response.ok) return;
      } catch {
        return;
      }
    } else {
      recordLocalAudit("승계 정책 변경", "성북구 기본 정책", `수락 제한시간 ${escalationTimeout}분`);
    }
    setPolicySaved(true);
  }

  function advanceEscalation() {
    const activeIndex = escalationContacts.findIndex((contact) => contact.status === "sent");
    if (activeIndex < 0 || activeIndex >= escalationContacts.length - 1) return;
    const now = new Date().toLocaleTimeString("ko-KR", { hour: "2-digit", minute: "2-digit", hour12: false });
    setEscalationContacts((current) => current.map((contact, index) => {
      if (index === activeIndex) return { ...contact, status: "expired", time: `${escalationTimeout}분 만료` };
      if (index === activeIndex + 1) return { ...contact, status: "sent", time: now };
      return contact;
    }));
    recordLocalAudit("만료 연락 자동 승계", "INC-DEMO-001", `${activeIndex + 2}순위 연락 생성`);
  }

  function acknowledgeCurrentEscalation() {
    const active = escalationContacts.find((contact) => contact.status === "sent");
    if (!active || (demoRole !== "admin" && active.recipientRole !== demoRole)) return;
    setEscalationContacts((current) => current.map((contact) =>
      contact.step === active.step ? { ...contact, status: "acknowledged", time: "방금 수락" } : contact,
    ));
    recordLocalAudit("연락 수락", "INC-DEMO-001", `${active.step}순위 ${access.roleLabel} 수락`);
  }

  function resetEscalationDemo() {
    setEscalationContacts(initialEscalationContacts);
    setPolicySaved(false);
  }

  async function updateConsent(nextStatus: ConsentStatus) {
    if (!access.canManageConsent || consentBusy) return;
    const reasons: Record<ConsentStatus, string> = {
      active: "대상자가 가상 생활 신호 수집 재개에 동의함",
      paused: "대상자 요청으로 생활 신호 수집을 일시 중지함",
      withdrawn: "대상자 요청에 따라 생활 신호 수집 동의를 철회함",
    };
    setConsentBusy(true);
    try {
      if (apiBaseUrl && apiToken) {
        const response = await fetch(`${apiBaseUrl}/residents/${selected.id}/consent`, {
          method: "POST",
          headers: {
            Authorization: `Bearer ${apiToken}`,
            "Content-Type": "application/json",
          },
          body: JSON.stringify({ status: nextStatus.toUpperCase(), reason: reasons[nextStatus] }),
        });
        if (!response.ok) return;
      }
      const now = new Date().toLocaleString("ko-KR", { hour12: false });
      const historyItem: ConsentHistory = {
        id: `consent-local-${Date.now()}`,
        status: nextStatus,
        reason: reasons[nextStatus],
        changedBy: access.name,
        changedAt: now,
      };
      setConsents((current) => ({
        ...current,
        [selected.id]: {
          status: nextStatus,
          reason: reasons[nextStatus],
          changedBy: access.name,
          changedAt: now,
          history: [historyItem, ...(current[selected.id]?.history ?? [])],
        },
      }));
      recordLocalAudit("수집 동의 변경", `${selected.name} 님`, `${nextStatus.toUpperCase()} · ${reasons[nextStatus]}`);
    } finally {
      setConsentBusy(false);
    }
  }

  function acknowledgeResident() {
    if (!isAcknowledged) {
      setAcknowledged((current) => [...current, selected.id]);
      recordLocalAudit("확인 업무 수락", `${selected.name} 님`, "담당자가 안전 확인 업무를 수락함");
    }
  }

  function advanceWorkflow() {
    const nextStage = Math.min(workflowStage + 1, workflowSteps.length - 1);
    setWorkflowStage(nextStage);
    const notes = [
      "AI 스피커로 첫 번째 안전 확인 질문을 보냈습니다.",
      "1차 미응답을 기록하고 두 번째 확인을 시작했습니다.",
      "2차 미응답으로 보호자 SMS와 사회복지사 앱 알림을 기록했습니다.",
      "서지현 사회복지사가 현장 확인 업무를 수락했습니다.",
      "전화로 안전을 확인해 사건을 완료했습니다.",
    ];
    setWorkflowNote(notes[workflowStage] ?? notes[notes.length - 1]);
    recordLocalAudit("안전 확인 단계 진행", "INC-DEMO-001", workflowSteps[nextStage].label);
  }

  function resolveSafe() {
    setWorkflowStage(workflowSteps.length - 1);
    setWorkflowNote("AI 스피커 응답으로 안전이 확인되어 외부 알림 없이 사건을 종료했습니다.");
  }

  function resetWorkflow() {
    setWorkflowStage(0);
    setWorkflowNote("무신호 기준을 넘어 안전 확인 사건이 생성되었습니다.");
  }

  return (
    <main className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <span className="brand-mark" aria-hidden="true">안</span>
          <div>
            <strong>안심결</strong>
            <span>생활안전 모니터링</span>
          </div>
        </div>

        <nav className="primary-nav" aria-label="주 메뉴">
          <a className="nav-item active" href="#dashboard" aria-current="page">
            <span className="nav-symbol">01</span>통합 현황
          </a>
          <a className="nav-item" href="#residents">
            <span className="nav-symbol">02</span>대상자 관리
          </a>
          <a className="nav-item" href="#live-monitor">
            <span className="nav-symbol">03</span>실시간 신호
          </a>
          <a className="nav-item" href="#patterns">
            <span className="nav-symbol">04</span>생활 패턴
          </a>
          <a className="nav-item" href="#incidents">
            <span className="nav-symbol">05</span>확인 사건
            <span className="nav-count">{urgentCount}</span>
          </a>
          <a className="nav-item" href="#devices">
            <span className="nav-symbol">06</span>기기 상태
          </a>
          <a className="nav-item" href="#audit-logs">
            <span className="nav-symbol">07</span>감사 로그
          </a>
          <a className="nav-item" href="#automatic-monitoring">
            <span className="nav-symbol">08</span>자동 평가
          </a>
          <a className="nav-item" href="#escalation-policy">
            <span className="nav-symbol">09</span>승계 정책
          </a>
          <a className="nav-item" href="#consent-management">
            <span className="nav-symbol">10</span>동의 관리
          </a>
          <a className="nav-item" href="#operations-kpi">
            <span className="nav-symbol">11</span>운영 KPI
          </a>
        </nav>

        <div className="sidebar-spacer" />

        <div className="coverage-card">
          <span className="eyebrow light">현재 접근 범위</span>
          <strong>{access.region}</strong>
          <div className="coverage-bar"><span style={{ width: `${Math.max(18, (scopedResidents.length / residents.length) * 100)}%` }} /></div>
          <p>{scopedResidents.length}명의 가상 대상자 정보가 허용되었습니다.</p>
        </div>

        <div className="profile">
          <span className="avatar">{access.shortName}</span>
          <div>
            <strong>{access.name}</strong>
            <span>{access.region}</span>
          </div>
          <button aria-label="내 정보 열기">•••</button>
        </div>
      </aside>

      <section className="workspace" id="dashboard">
        <header className="topbar">
          <div>
            <p className="eyebrow">2026년 8월 10일 월요일</p>
            <h1>안녕하세요, {access.name}님</h1>
            <p className="intro">현재 허용된 범위에서 위험 신호가 있는 대상자부터 확인해 주세요.</p>
          </div>
          <div className="topbar-actions">
            <button className={isLive ? "live-chip" : "live-chip paused"} onClick={() => setIsLive((current) => !current)}>
              <i /> {apiBaseUrl ? "FastAPI 연결" : "가상 실시간"} · {isLive ? "수신 중" : "일시정지"}
            </button>
            <button className="quiet-button">마지막 갱신 {lastUpdate}</button>
          </div>
        </header>

        <section className="access-demo" aria-label="포트폴리오 데모 역할 전환">
          <div className="access-demo-copy">
            <span className="demo-lock" aria-hidden="true">권한</span>
            <div><strong>역할·담당 범위 시뮬레이션</strong><p>포트폴리오용 데모 토큰이며 실제 운영 인증이 아닙니다.</p></div>
          </div>
          <div className="access-scope">
            <span>{access.roleLabel}</span>
            <b>{access.region}</b>
            <small>대상자 {scopedResidents.length}명</small>
          </div>
          <label className="role-switcher">
            <span>데모 역할</span>
            <select value={demoRole} onChange={(event) => setDemoRole(event.target.value as DemoRole)}>
              <option value="worker">사회복지사 · 담당 권역</option>
              <option value="guardian">보호자 · 연결 가족</option>
              <option value="admin">관리자 · 전체 권역</option>
            </select>
          </label>
        </section>

        <section className="summary-grid" aria-label="오늘의 상태 요약">
          <article className="summary-card total">
            <div className="summary-top"><span>관리 대상</span><span className="mini-mark">전체</span></div>
            <strong>{scopedResidents.length}<small>명</small></strong>
            <p>현재 역할에서 접근 가능</p>
          </article>
          <article className="summary-card urgent-card">
            <div className="summary-top"><span>긴급 확인</span><span className="pulse-dot" /></div>
            <strong>{urgentCount}<small>명</small></strong>
            <p>즉시 확인이 필요합니다</p>
          </article>
          <article className="summary-card check-card">
            <div className="summary-top"><span>확인·관찰</span><span className="mini-mark amber">주의</span></div>
            <strong>{attentionCount}<small>명</small></strong>
            <p>기준시간에 근접했습니다</p>
          </article>
          <article className="summary-card normal-card">
            <div className="summary-top"><span>정상</span><span className="mini-mark green">안정</span></div>
            <strong>{normalCount}<small>명</small></strong>
            <p>생활 신호가 확인됐습니다</p>
          </article>
        </section>

        <section className="priority-banner" aria-label="최우선 확인 대상">
          <div className="priority-indicator"><span>!</span></div>
          <div className="priority-copy">
            <span className="eyebrow urgent-text">최우선 확인</span>
            <h2>김영자 님, 4시간 20분 동안 생활 신호가 없습니다.</h2>
            <p>AI 스피커 2회 호출에도 응답이 없으며 모든 센서 통신은 정상입니다.</p>
          </div>
          <div className="priority-actions">
            <button
              className={isAcknowledged ? "button acknowledged" : "button primary"}
              onClick={acknowledgeResident}
            >
              {isAcknowledged ? "담당 수락 완료" : "내가 확인하기"}
            </button>
            <button className="button secondary" onClick={() => setSelectedId("resident-001")}>상세 보기</button>
          </div>
        </section>

        <section className="monitoring-panel panel" id="automatic-monitoring" aria-label="자동 안전 모니터링">
          <div className="monitoring-heading">
            <div>
              <span className="eyebrow">Automatic safety evaluation</span>
              <div className="monitoring-title-line">
                <h2>자동 안전 모니터링</h2>
                <span className="monitoring-health"><i /> 실행기 정상</span>
              </div>
              <p>등록된 대상자를 한 번에 평가하고 위험 상태와 새 확인 사건을 실행 이력으로 남깁니다.</p>
            </div>
            <button
              className="button monitoring-run-button"
              onClick={() => void runMonitoringNow()}
              disabled={!access.canRunMonitoring || monitoringBusy}
            >
              {monitoringBusy ? "평가 중…" : access.canRunMonitoring ? "지금 전체 평가" : "실행 권한 없음"}
            </button>
          </div>

          {latestMonitoringRun ? (
            <div className="monitoring-layout">
              <article className="monitoring-latest">
                <div className="monitoring-run-meta">
                  <span>최근 실행</span>
                  <time>{latestMonitoringRun.time}</time>
                  <b>완료</b>
                </div>
                <div className="monitoring-total">
                  <span>평가 대상</span>
                  <strong>{latestMonitoringRun.residents}<small>명</small></strong>
                  <p>{latestMonitoringRun.trigger}</p>
                </div>
                <div className="monitoring-status-grid">
                  <div className="normal"><span>정상</span><strong>{latestMonitoringRun.normal}</strong></div>
                  <div className="observe"><span>관찰</span><strong>{latestMonitoringRun.observe}</strong></div>
                  <div className="checking"><span>본인 확인</span><strong>{latestMonitoringRun.checking}</strong></div>
                  <div className="device"><span>기기 점검</span><strong>{latestMonitoringRun.device}</strong></div>
                  <div className="away"><span>외출</span><strong>{latestMonitoringRun.away}</strong></div>
                </div>
                <div className="monitoring-incident-result">
                  <span className={latestMonitoringRun.incidents > 0 ? "created" : "none"}>사건</span>
                  <strong>새 확인 사건 {latestMonitoringRun.incidents}건</strong>
                  <p>{latestMonitoringRun.incidents > 0 ? "중복 사건은 만들지 않고 기존 열린 사건을 재사용합니다." : "새로 생성할 확인 사건이 없습니다."}</p>
                </div>
              </article>

              <aside className="monitoring-history">
                <div className="monitoring-history-heading"><strong>최근 실행 이력</strong><span>SQLite 저장</span></div>
                <ol>
                  {visibleMonitoringRuns.slice(0, 4).map((run, index) => (
                    <li key={run.id}>
                      <span className={index === 0 ? "run-dot current" : "run-dot"} />
                      <time>{run.time}</time>
                      <div><strong>{run.residents}명 평가 완료</strong><p>{run.trigger}</p></div>
                      <span className={run.incidents > 0 ? "incident-count active" : "incident-count"}>사건 {run.incidents}</span>
                    </li>
                  ))}
                </ol>
                <p className="monitoring-note">운영 환경에서는 외부 스케줄러가 5분마다 CLI 또는 API를 호출하도록 연결할 수 있습니다.</p>
              </aside>
            </div>
          ) : (
            <div className="monitoring-locked">
              <strong>보호자 역할은 자동 평가를 실행하거나 운영 이력을 조회할 수 없습니다.</strong>
              <p>연결된 가족의 안전 상태와 본인 확인 요청만 확인할 수 있습니다.</p>
            </div>
          )}
        </section>

        <section className="analytics-panel panel" id="operations-kpi" aria-label="기간별 운영 핵심 성과지표">
          <div className="analytics-heading">
            <div>
              <span className="eyebrow">Operational intelligence</span>
              <div className="analytics-title-line">
                <h2>운영 KPI·대응 성과</h2>
                {analyticsSummary && <span>{analyticsSummary.scope} · {analyticsSummary.residents}명</span>}
              </div>
              <p>알림 수가 아니라 안전 확인 속도, 자동 종료, 승계 부담과 장기 미해결을 함께 봅니다.</p>
            </div>
            <div className="analytics-period" role="group" aria-label="KPI 조회 기간">
              {[7, 30, 90].map((days) => (
                <button key={days} className={analyticsDays === days ? "active" : ""} onClick={() => setAnalyticsDays(days)} disabled={!access.canReadAnalytics}>{days}일</button>
              ))}
            </div>
          </div>

          {analyticsSummary ? (
            <div className="analytics-layout">
              <div className="kpi-overview">
                <div className="kpi-card response-time">
                  <span>평균 연락 수락</span>
                  <strong>{analyticsSummary.averageAckMinutes ?? "—"}<small>{analyticsSummary.averageAckMinutes === null ? "데이터 없음" : "분"}</small></strong>
                  <p>알림 발송부터 담당자 수락까지</p>
                </div>
                <div className="kpi-card safe-rate">
                  <span>안전 확인 종료율</span>
                  <strong>{analyticsSummary.resolutionRate}<small>%</small></strong>
                  <p>{analyticsSummary.resolvedSafe}건 안전 종료</p>
                </div>
                <div className="kpi-card auto-rate">
                  <span>AI 스피커 자동 종료</span>
                  <strong>{analyticsSummary.autoCheckRate}<small>%</small></strong>
                  <p>사람 연락 전 안전 응답 확인</p>
                </div>
                <div className="kpi-card handoff-rate">
                  <span>다음 연락망 승계율</span>
                  <strong>{analyticsSummary.handoffRate}<small>%</small></strong>
                  <p>1순위 미수락 후 자동 승계</p>
                </div>
              </div>

              <div className="analytics-chart-card">
                <div className="chart-heading">
                  <div><strong>생활 신호·확인 사건 추세</strong><p>최근 {Math.min(analyticsDays, 14)}일 표시</p></div>
                  <div className="chart-legend"><span><i className="event" />생활 신호</span><span><i className="incident" />확인 사건</span></div>
                </div>
                <div className="analytics-chart" role="img" aria-label="일별 생활 신호 수와 확인 사건 수 막대 차트">
                  {analyticsSummary.trend.map((item, index) => (
                    <div className="analytics-day" key={item.date} title={`${item.date} · 신호 ${item.events}건 · 사건 ${item.incidents}건`}>
                      <div className="bar-track"><i style={{ height: `${Math.max(8, item.events / analyticsMaxEvents * 100)}%` }} />{item.incidents > 0 && <b>{item.incidents}</b>}</div>
                      <span>{index === 0 || index === analyticsSummary.trend.length - 1 || index % 4 === 0 ? item.date.slice(5).replace("-", "/") : ""}</span>
                    </div>
                  ))}
                </div>
                <div className="analytics-totals">
                  <span><b>{analyticsSummary.events.toLocaleString()}</b> 수신 이벤트</span>
                  <span><b>{analyticsSummary.incidents}</b> 생성 사건</span>
                  <span><b>{analyticsSummary.unresolved}</b> 미해결 사건</span>
                  <span><b>{analyticsSummary.collectionStopped}</b> 수집 중지 대상</span>
                </div>
              </div>

              <aside className="operations-focus">
                <span className="eyebrow light">Needs attention</span>
                <h3>운영 집중 지표</h3>
                <div className={analyticsSummary.unresolved > 0 ? "focus-number warning" : "focus-number"}><strong>{analyticsSummary.unresolved}</strong><span>장기 미해결 사건</span></div>
                <div className="focus-number"><strong>{analyticsSummary.collectionStopped}</strong><span>수집 중지·철회</span></div>
                <p>미해결 사건은 담당자 수락·현장 확인 여부를 우선 검토하고, 수집 중지는 대상자의 선택을 그대로 유지합니다.</p>
              </aside>
            </div>
          ) : (
            <div className="analytics-locked">
              <span aria-hidden="true">권한</span>
              <div><strong>보호자 역할에서는 기관 운영 통계를 볼 수 없습니다.</strong><p>연결된 가족의 현재 상태·동의·확인 요청만 제공해 정보 노출을 최소화합니다.</p></div>
            </div>
          )}
        </section>

        <section className="live-monitor panel" id="live-monitor" aria-label="실시간 생활 신호">
          <div className="live-heading">
            <div>
              <span className="eyebrow">Live activity signals</span>
              <div className="live-title-line">
                <h2>실시간 생활 신호</h2>
                <span className={isLive ? "stream-state" : "stream-state paused"}>
                  <i /> {isLive ? "LIVE" : "PAUSED"}
                </span>
              </div>
              <p>{apiBaseUrl ? "FastAPI 이벤트 저장소를 2초마다 확인합니다." : "가상 센서 이벤트가 2.4초마다 생성됩니다."}</p>
            </div>
            <div className="live-controls">
              {!apiBaseUrl && (
                <label>
                  <span>시나리오</span>
                  <select value={scenario} onChange={(event) => setScenario(event.target.value as Scenario)}>
                    <option value="normal">일상 생활</option>
                    <option value="watch">주의 신호 포함</option>
                    <option value="emergency">긴급 신호 포함</option>
                  </select>
                </label>
              )}
              <button className="stream-toggle" onClick={() => setIsLive((current) => !current)}>
                {isLive ? "일시정지" : "수신 재개"}
              </button>
            </div>
          </div>

          <div className="live-grid">
            <div className="signal-chart-card">
              <div className="signal-metrics">
                <div><span>최근 1분 수신</span><strong>{receivedCount}<small>건</small></strong></div>
                <div><span>온라인 게이트웨이</span><strong>23<small>/ 24</small></strong></div>
                <div><span>평균 수신 지연</span><strong>0.8<small>초</small></strong></div>
              </div>
              <div className="chart-heading">
                <div><strong>이벤트 수신량</strong><span>최근 60초</span></div>
                <div className="chart-legend"><i /> 생활 신호</div>
              </div>
              <div className="signal-chart" aria-label="최근 60초 이벤트 수신량 막대 그래프">
                {signalHistory.map((height, index) => (
                  <span key={`${index}-${height}`} style={{ height: `${height}%` }} />
                ))}
              </div>
              <div className="chart-axis"><span>60초 전</span><span>30초 전</span><span>현재</span></div>
            </div>

            <div className="event-feed-card">
              <div className="feed-heading">
                <div><strong>최근 수신 이벤트</strong><span>{visibleLiveEvents.length}건 표시</span></div>
                <span className="feed-source">{apiBaseUrl ? "API" : "SIMULATION"}</span>
              </div>
              <div className="event-feed" aria-live="polite">
                {visibleLiveEvents.map((event) => (
                  <button key={event.id} className="feed-row" onClick={() => setSelectedId(event.residentId)}>
                    <time>{event.time}</time>
                    <span className={`feed-dot ${event.tone}`} />
                    <span className="feed-person"><strong>{event.resident}</strong><small>{event.device}</small></span>
                    <span className={`feed-signal ${event.tone}`}>{event.signal}</span>
                  </button>
                ))}
              </div>
            </div>
          </div>
        </section>

        <section className="pattern-panel panel" id="patterns" aria-label="개인별 생활 패턴 분석">
          <div className="pattern-heading">
            <div>
              <span className="eyebrow">Personal activity baseline</span>
              <h2>개인별 생활 패턴 기준선</h2>
              <p>고정 임계값을 대체하지 않고, 대상자별 평소 생활 흐름을 보조 근거로 제공합니다.</p>
            </div>
            <div className="pattern-person-picker" role="group" aria-label="패턴 대상자 선택">
              {scopedResidents.map((resident) => (
                <button
                  key={`pattern-${resident.id}`}
                  className={selectedId === resident.id ? "active" : ""}
                  onClick={() => setSelectedId(resident.id)}
                  aria-label={`${resident.name}님 생활 패턴 보기`}
                >
                  {resident.name.slice(0, 1)}
                </button>
              ))}
            </div>
          </div>

          <div className="pattern-layout">
            <article className={`pattern-insight ${pattern.status}`}>
              <div className="pattern-person">
                <span className="detail-avatar">{selected.name.slice(0, 1)}</span>
                <div><strong>{selected.name} 님</strong><p>{pattern.sampleDays}일 데이터 · 신뢰도 {pattern.confidence}</p></div>
                <span className={`pattern-badge ${pattern.status}`}>
                  {pattern.status === "deviation" ? "패턴 이탈" : pattern.status === "within" ? "평소 범위" : "학습 중"}
                </span>
              </div>
              <blockquote>{pattern.insight}</blockquote>
              <div className="gap-comparison">
                <div><span>개인화 관찰 기준</span><strong>{pattern.observeAfter || "—"}<small>{pattern.observeAfter ? "분" : ""}</small></strong></div>
                <div><span>현재 무활동</span><strong>{pattern.currentInactive || "—"}<small>{pattern.currentInactive ? "분" : ""}</small></strong></div>
                <div className="gap-meter" aria-label="개인화 관찰 기준과 현재 무활동 비교">
                  <span style={{ width: `${pattern.observeAfter ? Math.min(100, (pattern.currentInactive / pattern.observeAfter) * 60) : 0}%` }} />
                  <i style={{ left: "60%" }} />
                </div>
              </div>
            </article>

            <article className="pattern-detail-card">
              <div className="pattern-metrics">
                <div><span>평소 활동 시작</span><strong>{pattern.firstActivity}</strong></div>
                <div><span>평소 활동 종료</span><strong>{pattern.lastActivity}</strong></div>
                <div><span>하루 중앙 신호량</span><strong>{pattern.dailySignals || "—"}<small>{pattern.dailySignals ? "건" : ""}</small></strong></div>
                <div><span>평소 신호 간격</span><strong>{pattern.typicalGap || "—"}<small>{pattern.typicalGap ? "분" : ""}</small></strong></div>
              </div>
              <div className="weekly-heading"><strong>최근 요일별 생활 신호</strong><span>가상 학습 데이터</span></div>
              <div className="weekly-bars">
                {pattern.weekdaySignals.map((value, index) => (
                  <div key={`${selected.id}-weekday-${index}`}>
                    <span style={{ height: `${Math.max(5, (value / 24) * 100)}%` }} />
                    <small>{["월", "화", "수", "목", "금", "토", "일"][index]}</small>
                  </div>
                ))}
              </div>
            </article>
          </div>
        </section>

        <section className="workflow-panel panel" id="incidents" aria-label="안전 확인 워크플로 시뮬레이션">
          <div className="workflow-heading">
            <div>
              <span className="eyebrow">End-to-end safety workflow</span>
              <h2>안전 확인 사건 시뮬레이션</h2>
              <p>실제 문자는 보내지 않고, 포트폴리오 시연을 위한 알림 이력만 생성합니다.</p>
            </div>
            <span className={`workflow-status stage-${workflowStage}`}>
              {workflowStage === 5 ? "처리 완료" : workflowStage >= 3 ? "담당자 승계" : "자동 확인 중"}
            </span>
          </div>

          <div className="workflow-layout">
            <ol className="workflow-track">
              {workflowSteps.map((step, index) => (
                <li
                  key={step.label}
                  className={index < workflowStage ? "done" : index === workflowStage ? "current" : "pending"}
                >
                  <span className="workflow-index">{index < workflowStage ? "✓" : index + 1}</span>
                  <div>
                    <strong>{step.label}</strong>
                    <p>{step.detail}</p>
                  </div>
                  <span className="workflow-channel">{step.channel}</span>
                </li>
              ))}
            </ol>

            <aside className="workflow-console">
              <div className="console-topline">
                <span>사건 INC-DEMO-001</span>
                <time>{lastUpdate}</time>
              </div>
              <div className="console-person">
                <span className="detail-avatar">김</span>
                <div><strong>김영자 님</strong><p>성북구 길음동 · 센서 통신 정상</p></div>
              </div>
              <div className="console-log" aria-live="polite">
                <span>현재 처리 결과</span>
                <strong>{workflowSteps[workflowStage].label}</strong>
                <p>{workflowNote}</p>
              </div>
              {workflowStage === 3 && (
                <div className="notification-preview">
                  <span><b>SMS</b> 보호자 · 전송 기록</span>
                  <span><b>PUSH</b> 사회복지사 · 전송 기록</span>
                </div>
              )}
              <div className="workflow-actions">
                {workflowStage < workflowSteps.length - 1 ? (
                  <button className="button primary workflow-next" onClick={advanceWorkflow} disabled={!access.canManageIncident}>
                    {workflowStage === 0 ? "1차 확인 시작" : workflowStage === 1 ? "1차 미응답" : workflowStage === 2 ? "2차 미응답·승계" : workflowStage === 3 ? "업무 수락" : "안전 확인 완료"}
                  </button>
                ) : (
                  <button className="button primary workflow-next" onClick={resetWorkflow}>다시 시연하기</button>
                )}
                {workflowStage < 3 && access.canManageIncident && (
                  <button className="button secondary" onClick={resolveSafe}>안전 응답 수신</button>
                )}
              </div>
              {!access.canManageIncident && <p className="readonly-note">보호자는 사건 진행을 변경할 수 없으며 안전 응답만 별도 기록할 수 있습니다.</p>}
            </aside>
          </div>
        </section>

        <section className="escalation-panel panel" id="escalation-policy" aria-label="연락 순서와 자동 승계 정책">
          <div className="escalation-heading">
            <div>
              <span className="eyebrow">Timed contact escalation</span>
              <h2>연락 순서·자동 승계 정책</h2>
              <p>한 번에 한 연락 대상만 알리고, 제한시간 내 수락하지 않으면 다음 순서로 자동 승계합니다.</p>
            </div>
            <div className="policy-control">
              <label>
                <span>수락 제한시간</span>
                <select
                  value={escalationTimeout}
                  onChange={(event) => { setEscalationTimeout(Number(event.target.value)); setPolicySaved(false); }}
                  disabled={!access.canManagePolicy}
                >
                  <option value={10}>10분</option>
                  <option value={15}>15분</option>
                  <option value={30}>30분</option>
                </select>
              </label>
              <button className="button policy-save" onClick={() => void saveEscalationPolicy()} disabled={!access.canManagePolicy}>
                {policySaved ? "정책 저장 완료" : access.canManagePolicy ? "정책 저장" : "관리자만 변경"}
              </button>
            </div>
          </div>

          <div className="escalation-layout">
            <ol className="contact-chain" aria-label="연락 순서">
              {escalationContacts.map((contact, index) => (
                <li className={contact.status} key={`${contact.step}-${contact.recipient}`}>
                  <div className="contact-step"><span>{contact.step}</span>{index < escalationContacts.length - 1 && <i />}</div>
                  <div className="contact-card">
                    <div className="contact-card-top">
                      <span className={`contact-role ${contact.recipientRole}`}>{roleProfiles[contact.recipientRole].roleLabel}</span>
                      <span className={`contact-status ${contact.status}`}>
                        {contact.status === "sent" ? "수락 대기" : contact.status === "expired" ? "시간 만료" : contact.status === "acknowledged" ? "수락 완료" : "대기"}
                      </span>
                    </div>
                    <strong>{contact.recipient}</strong>
                    <p><b>{contact.channel}</b> · {contact.time}{contact.status === "sent" ? ` · ${escalationTimeout}분 내 수락` : ""}</p>
                  </div>
                </li>
              ))}
            </ol>

            <aside className="escalation-console">
              <div className="escalation-console-top">
                <span>승계 시뮬레이션</span><b>INC-DEMO-001</b>
              </div>
              <div className="escalation-current">
                <span>현재 연락 상태</span>
                <strong>{activeEscalation ? `${activeEscalation.step}순위 · ${activeEscalation.recipient}` : "연락 수락 완료"}</strong>
                <p>{activeEscalation ? `${activeEscalation.channel} 전송 후 ${escalationTimeout}분 동안 수락을 기다립니다.` : "담당자가 확인 업무를 수락해 자동 승계를 중지했습니다."}</p>
              </div>
              <div className="escalation-actions">
                {activeEscalation && activeEscalation.step < escalationContacts.length && (
                  <button className="button secondary" onClick={advanceEscalation} disabled={!access.canManageIncident}>제한시간 경과 시연</button>
                )}
                {activeEscalation && (
                  <button className="button escalation-ack" onClick={acknowledgeCurrentEscalation} disabled={!canAcknowledgeEscalation}>현재 연락 수락</button>
                )}
                {!activeEscalation && <button className="button secondary" onClick={resetEscalationDemo}>다시 시연하기</button>}
              </div>
              <p className="escalation-permission">
                {access.canManagePolicy ? "관리자는 연락 순서와 제한시간을 변경할 수 있습니다." : canAcknowledgeEscalation ? `${access.roleLabel} 순서의 연락을 수락할 수 있습니다.` : `${access.roleLabel}는 현재 단계에서 정책을 변경하거나 연락을 수락할 수 없습니다.`}
              </p>
            </aside>
          </div>
        </section>

        <section className="consent-panel panel" id="consent-management" aria-label="생활 신호 수집 동의 관리">
          <div className="consent-heading">
            <div>
              <span className="eyebrow">Privacy by design</span>
              <h2>동의·수집 제어</h2>
              <p>대상자의 선택에 따라 신규 생활 신호 수집을 즉시 중지하고 모든 변경 이력을 남깁니다.</p>
            </div>
            <label className="consent-person-picker">
              <span>동의 확인 대상</span>
              <select value={selected.id} onChange={(event) => setSelectedId(event.target.value)}>
                {scopedResidents.map((resident) => <option key={resident.id} value={resident.id}>{resident.name} 님 · {resident.area}</option>)}
              </select>
            </label>
          </div>

          <div className="consent-layout">
            <div className={`consent-status-card ${selectedConsent.status}`} aria-live="polite">
              <div className="consent-status-top">
                <span className="consent-shield" aria-hidden="true">동의</span>
                <span className={`consent-badge ${selectedConsent.status}`}>
                  {selectedConsent.status === "active" ? "수집 동의 활성" : selectedConsent.status === "paused" ? "수집 일시 중지" : "동의 철회"}
                </span>
              </div>
              <h3>{selected.name} 님의 생활 신호</h3>
              <p className="consent-reason">{selectedConsent.reason}</p>
              <dl className="consent-meta">
                <div><dt>현재 수집</dt><dd>{selectedConsent.status === "active" ? "신규 이벤트 허용" : "신규 이벤트 차단"}</dd></div>
                <div><dt>마지막 변경</dt><dd>{selectedConsent.changedAt}</dd></div>
                <div><dt>변경 기록자</dt><dd>{selectedConsent.changedBy}</dd></div>
              </dl>
              <div className="consent-actions">
                {selectedConsent.status !== "active" && <button className="button consent-resume" onClick={() => void updateConsent("active")} disabled={consentBusy}>수집 재개</button>}
                {selectedConsent.status === "active" && <button className="button secondary" onClick={() => void updateConsent("paused")} disabled={consentBusy}>일시 중지</button>}
                {selectedConsent.status !== "withdrawn" && <button className="button consent-withdraw" onClick={() => void updateConsent("withdrawn")} disabled={consentBusy}>동의 철회</button>}
              </div>
              <p className="consent-safety-note">철회해도 기존 사건·감사 기록은 정책에 따라 보존되며, 새로운 센서 이벤트만 받지 않습니다.</p>
            </div>

            <div className="consent-details">
              <div className="collection-scope">
                <span className="eyebrow">Collection scope</span>
                <h3>수집하는 최소 항목</h3>
                <div className="scope-tags" aria-label="수집 항목">
                  <span>기기 식별자</span><span>이벤트 종류</span><span>발생 시각</span><span>기기 상태</span>
                </div>
                <p>카메라 영상, 상시 음성 원본, 실제 건강정보는 수집하지 않습니다.</p>
              </div>
              <div className="consent-history">
                <div className="consent-history-title"><h3>동의 변경 이력</h3><span>{selectedConsent.history.length}건</span></div>
                {selectedConsent.history.length > 0 ? (
                  <ol>
                    {selectedConsent.history.slice(0, 4).map((item) => (
                      <li key={item.id}>
                        <span className={`history-dot ${item.status}`} />
                        <div><strong>{item.status === "active" ? "수집 재개" : item.status === "paused" ? "일시 중지" : "동의 철회"}</strong><p>{item.reason}</p><small>{item.changedAt} · {item.changedBy}</small></div>
                      </li>
                    ))}
                  </ol>
                ) : <p className="empty-consent-history">변경 이력이 없습니다. 최초 동의 상태를 유지하고 있습니다.</p>}
              </div>
            </div>
          </div>
        </section>

        <section className="audit-panel panel" id="audit-logs" aria-label="운영 감사 로그">
          <div className="audit-heading">
            <div>
              <span className="eyebrow">Accountable access history</span>
              <h2>운영 감사 로그</h2>
              <p>{demoRole === "admin" ? "관리자는 모든 역할의 접근과 조치 결과를 검토합니다." : `${access.roleLabel}는 본인 계정에서 발생한 기록만 확인합니다.`}</p>
            </div>
            <div className="audit-summary">
              <span><b>{visibleAuditLogs.length}</b> 전체 기록</span>
              <span className={deniedAuditCount > 0 ? "has-denied" : ""}><b>{deniedAuditCount}</b> 거부</span>
            </div>
          </div>
          <div className="audit-table" role="table" aria-label="권한별 접근 기록">
            <div className="audit-row audit-header" role="row">
              <span>시간</span><span>행위자</span><span>작업</span><span>대상</span><span>결과</span>
            </div>
            {visibleAuditLogs.map((log) => (
              <div className="audit-row" role="row" key={log.id}>
                <time>{log.time}</time>
                <span className="audit-actor"><strong>{log.actor}</strong><small>{roleProfiles[log.actorRole].roleLabel}</small></span>
                <span className="audit-action"><strong>{log.action}</strong><small>{log.detail}</small></span>
                <span className="audit-resource">{log.resource}</span>
                <span className={`audit-outcome ${log.outcome}`}>{log.outcome === "allowed" ? "허용" : "거부"}</span>
              </div>
            ))}
          </div>
          <p className="audit-footnote">SQLite에 행위자·역할·작업·대상·결과·시간을 저장하며, 포트폴리오 데모에서는 실제 개인정보를 사용하지 않습니다.</p>
        </section>

        <section className="content-grid">
          <section className="panel resident-panel" id="residents">
            <div className="panel-heading">
              <div>
                <span className="eyebrow">대상자 모니터링</span>
                <h2>현재 안전 상태</h2>
              </div>
              <button className="text-button">전체 대상자 보기 <span>→</span></button>
            </div>

            <div className="filter-row" role="group" aria-label="상태 필터">
              {filters.map((item) => (
                <button
                  key={item.key}
                  className={filter === item.key ? "filter active" : "filter"}
                  onClick={() => setFilter(item.key)}
                >
                  {item.label}
                </button>
              ))}
              <span className="result-count">{filteredResidents.length}명</span>
            </div>

            <div className="resident-list">
              {filteredResidents.map((resident) => (
                <button
                  key={resident.id}
                  className={selected.id === resident.id ? "resident-row selected" : "resident-row"}
                  onClick={() => setSelectedId(resident.id)}
                  aria-label={`${resident.name}님 상세 상태 보기`}
                >
                  <span className={`status-rail ${resident.statusKey}`} />
                  <span className="resident-avatar">{resident.name.slice(0, 1)}</span>
                  <span className="resident-person">
                    <strong>{resident.name}</strong>
                    <small>{resident.age}세 · {resident.area}</small>
                  </span>
                  <span className="resident-signal">
                    <strong>{resident.lastSignal}</strong>
                    <small>{resident.lastSignalAt}</small>
                  </span>
                  <span className={`status-badge ${resident.statusKey}`}>{resident.status}</span>
                  <span className="inactive-time">{resident.inactive}</span>
                  <span className="row-arrow">›</span>
                </button>
              ))}
            </div>
          </section>

          <aside className="panel detail-panel" aria-live="polite">
            <div className="detail-heading">
              <div className="detail-avatar">{selected.name.slice(0, 1)}</div>
              <div>
                <div className="name-line">
                  <h2>{selected.name}</h2>
                  <span className={`status-badge ${selected.statusKey}`}>{selected.status}</span>
                </div>
                <p>{selected.age}세 · {selected.area}</p>
              </div>
              <button className="close-like" aria-label="대상자 메뉴">•••</button>
            </div>

            <div className={`assessment-box ${selected.statusKey}`}>
              <span>마지막 생활 신호 이후</span>
              <strong>{selected.inactive}</strong>
              <p>{selected.reason}</p>
            </div>

            <div className="detail-section">
              <div className="section-title"><h3>최근 생활 타임라인</h3><span>오늘</span></div>
              <ol className="timeline">
                {selected.timeline.map((item) => (
                  <li key={`${selected.id}-${item.time}-${item.label}`}>
                    <time>{item.time}</time>
                    <span className={`timeline-dot ${item.tone}`} />
                    <div><strong>{item.label}</strong><p>{item.detail}</p></div>
                  </li>
                ))}
              </ol>
            </div>

            <div className="detail-section device-section" id="devices">
              <div className="section-title"><h3>연결 기기</h3><span>{selected.devices.length}대</span></div>
              <div className="device-grid">
                {selected.devices.map((device) => (
                  <div className="device-item" key={`${selected.id}-${device.name}`}>
                    <span className={`device-dot ${device.tone}`} />
                    <span>{device.name}</span>
                    <strong className={device.tone}>{device.state}</strong>
                  </div>
                ))}
              </div>
            </div>

            <div className="contact-box">
              <span>우선 연락망</span>
              <strong>{selected.contact}</strong>
              <p>{selected.nextAction}</p>
            </div>

            <button
              className={isAcknowledged ? "detail-action acknowledged" : "detail-action"}
              onClick={acknowledgeResident}
              disabled={selected.statusKey === "normal"}
            >
              {selected.statusKey === "normal"
                ? "현재 확인이 필요하지 않습니다"
                : isAcknowledged
                  ? "내 담당으로 수락했습니다"
                  : "확인 업무 수락하기"}
            </button>
          </aside>
        </section>
      </section>
    </main>
  );
}
