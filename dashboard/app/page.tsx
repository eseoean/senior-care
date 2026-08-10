"use client";

import { useMemo, useState } from "react";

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

export default function Home() {
  const [filter, setFilter] = useState("all");
  const [selectedId, setSelectedId] = useState(residents[0].id);
  const [acknowledged, setAcknowledged] = useState<string[]>([]);

  const filteredResidents = useMemo(() => {
    if (filter === "all") return residents;
    if (filter === "attention") {
      return residents.filter((resident) =>
        ["urgent", "check", "device"].includes(resident.statusKey),
      );
    }
    return residents.filter((resident) => resident.statusKey === filter);
  }, [filter]);

  const selected =
    residents.find((resident) => resident.id === selectedId) ?? residents[0];
  const isAcknowledged = acknowledged.includes(selected.id);

  function acknowledgeResident() {
    if (!isAcknowledged) {
      setAcknowledged((current) => [...current, selected.id]);
    }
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
          <a className="nav-item" href="#incidents">
            <span className="nav-symbol">03</span>확인 사건
            <span className="nav-count">2</span>
          </a>
          <a className="nav-item" href="#devices">
            <span className="nav-symbol">04</span>기기 상태
          </a>
        </nav>

        <div className="sidebar-spacer" />

        <div className="coverage-card">
          <span className="eyebrow light">오늘의 관리 현황</span>
          <strong>24명 중 22명 확인</strong>
          <div className="coverage-bar"><span /></div>
          <p>확인이 필요한 2명을 먼저 살펴보세요.</p>
        </div>

        <div className="profile">
          <span className="avatar">서</span>
          <div>
            <strong>서지현 사회복지사</strong>
            <span>성북구 2권역</span>
          </div>
          <button aria-label="내 정보 열기">•••</button>
        </div>
      </aside>

      <section className="workspace" id="dashboard">
        <header className="topbar">
          <div>
            <p className="eyebrow">2026년 8월 10일 월요일</p>
            <h1>안녕하세요, 서지현님</h1>
            <p className="intro">오늘도 위험 신호가 있는 대상자부터 확인해 주세요.</p>
          </div>
          <div className="topbar-actions">
            <span className="live-chip"><i /> 가상 데이터 연결</span>
            <button className="quiet-button">마지막 갱신 12:20</button>
          </div>
        </header>

        <section className="summary-grid" aria-label="오늘의 상태 요약">
          <article className="summary-card total">
            <div className="summary-top"><span>관리 대상</span><span className="mini-mark">전체</span></div>
            <strong>24<small>명</small></strong>
            <p>담당 권역 등록 대상자</p>
          </article>
          <article className="summary-card urgent-card">
            <div className="summary-top"><span>긴급 확인</span><span className="pulse-dot" /></div>
            <strong>1<small>명</small></strong>
            <p>즉시 확인이 필요합니다</p>
          </article>
          <article className="summary-card check-card">
            <div className="summary-top"><span>확인·관찰</span><span className="mini-mark amber">주의</span></div>
            <strong>4<small>명</small></strong>
            <p>기준시간에 근접했습니다</p>
          </article>
          <article className="summary-card normal-card">
            <div className="summary-top"><span>정상</span><span className="mini-mark green">안정</span></div>
            <strong>18<small>명</small></strong>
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

            <div className="contact-box" id="incidents">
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
