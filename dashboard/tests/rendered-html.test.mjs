import assert from "node:assert/strict";
import test from "node:test";

async function render() {
  const workerUrl = new URL("../dist/server/index.js", import.meta.url);
  workerUrl.searchParams.set("test", `${process.pid}-${Date.now()}`);
  const { default: worker } = await import(workerUrl.href);

  return worker.fetch(
    new Request("http://localhost/", {
      headers: { accept: "text/html" },
    }),
    {
      ASSETS: {
        fetch: async () => new Response("Not found", { status: 404 }),
      },
    },
    {
      waitUntil() {},
      passThroughOnException() {},
    },
  );
}

test("server-renders the senior-care dashboard", async () => {
  const response = await render();
  assert.equal(response.status, 200);
  assert.match(response.headers.get("content-type") ?? "", /^text\/html\b/i);

  const html = await response.text();
  assert.match(html, /<title>안심결 \| 독거노인 생활안전 모니터링<\/title>/i);
  assert.match(html, /통합 현황/);
  assert.match(html, /김영자/);
  assert.match(html, /최우선 확인/);
  assert.match(html, /대상자 모니터링/);
  assert.match(html, /실시간 생활 신호/);
  assert.match(html, /최근 수신 이벤트/);
  assert.match(html, /개인별 생활 패턴 기준선/);
  assert.match(html, /개인화 관찰 기준/);
  assert.match(html, /역할·담당 범위 시뮬레이션/);
  assert.match(html, /사회복지사 · 담당 권역/);
  assert.match(html, /실제 운영 인증이 아닙니다/);
  assert.match(html, /운영 감사 로그/);
  assert.match(html, /허용/);
  assert.match(html, /거부/);
  assert.match(html, /SQLite에 행위자·역할·작업·대상·결과·시간을 저장/);
  assert.match(html, /자동 안전 모니터링/);
  assert.match(html, /지금 전체 평가/);
  assert.match(html, /새 확인 사건/);
  assert.match(html, /최근 실행 이력/);
  assert.match(html, /연락 순서·자동 승계 정책/);
  assert.match(html, /수락 제한시간/);
  assert.match(html, /제한시간 경과 시연/);
  assert.match(html, /현재 연락 수락/);
  assert.match(html, /동의·수집 제어/);
  assert.match(html, /수집 동의 활성/);
  assert.match(html, /동의 철회/);
  assert.match(html, /수집하는 최소 항목/);
  assert.match(html, /새로운 센서 이벤트만 받지 않습니다/);
  assert.match(html, /운영 KPI·대응 성과/);
  assert.match(html, /평균 연락 수락/);
  assert.match(html, /안전 확인 종료율/);
  assert.match(html, /다음 연락망 승계율/);
  assert.match(html, /생활 신호·확인 사건 추세/);
  assert.match(html, /장기 미해결 사건/);
  assert.match(html, /가상 센서 이벤트가 2.4초마다 생성됩니다/);
  assert.doesNotMatch(html, /codex-preview|Your site is taking shape|SkeletonPreview/);
});
