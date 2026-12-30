/**
 * Realistic user journey load test.
 * Simulates a financial analyst browsing the FinSight dashboard:
 *   1. Load dashboard (graph stats + alerts)
 *   2. Search for a company or risk term
 *   3. Open company detail (risk profile + connections)
 *   4. Run an AI question (only with --env AI_SHARE=0.4)
 *   5. Browse alerts
 *
 * This is the most representative load test for the full platform.
 *
 * Run:
 *   k6 run --env GATEWAY_URL=http://localhost:8000 tests/load/k6/user_journey.js
 */
import http from 'k6/http'
import { group, check, sleep } from 'k6'
import { assertOk, randomItem, thinkTime, TICKERS, QUERIES, AI_QUESTIONS, SLO_THRESHOLDS } from './lib/helpers.js'

const BASE = __ENV.GATEWAY_URL || 'http://localhost:8000'
const AI_SHARE = Number(__ENV.AI_SHARE || 0)   // 0.4 means 40% of users ask the AI a question

export const options = {
  scenarios: {
    analyst_journey: {
      executor:  'ramping-vus',
      stages: [
        { duration: '1m',  target: 10 },
        { duration: '5m',  target: 25 },
        { duration: '2m',  target: 50 },
        { duration: '2m',  target: 50 },
        { duration: '1m',  target: 0  },
      ],
    },
  },
  thresholds: {
    ...SLO_THRESHOLDS,
    'group_duration{group:::1. Dashboard load}':       ['p(95)<1500'],
    'group_duration{group:::2. Search}':               ['p(95)<3000'],
    'group_duration{group:::3. Company detail}':       ['p(95)<1000'],
    'group_duration{group:::5. Alerts}':               ['p(95)<500' ],
  },
}

export default function () {
  const ticker   = randomItem(TICKERS)
  const query    = randomItem(QUERIES)
  const question = randomItem(AI_QUESTIONS)

  // 1. Dashboard load — graph stats + recent alerts in parallel
  group('1. Dashboard load', () => {
    const responses = http.batch([
      { method: 'GET', url: `${BASE}/graph/stats` },
      { method: 'GET', url: `${BASE}/alerts?hours=24`   },
    ])
    assertOk(responses[0], 'graph-stats')
    check(responses[1], { 'alerts loaded': (r) => r.status === 200 })
  })
  thinkTime(1000, 3000)

  // 2. Search for a risk term
  group('2. Search', () => {
    const res = http.get(`${BASE}/search?q=${encodeURIComponent(query)}&mode=keyword&top=10`)
    assertOk(res, 'search')
  })
  thinkTime(1500, 4000)

  // 3. Click into a company
  group('3. Company detail', () => {
    const responses = http.batch([
      { method: 'GET', url: `${BASE}/graph/company/${ticker}/risk-profile` },
      { method: 'GET', url: `${BASE}/graph/company/${ticker}/connections`  },
    ])
    check(responses[0], { 'risk profile loaded': (r) => [200, 404].includes(r.status) })
    check(responses[1], { 'connections loaded':  (r) => [200, 404].includes(r.status) })
  })
  thinkTime(2000, 5000)

  // 4. Ask AI: off by default, because every question uses the AI provider's quota
  if (Math.random() < AI_SHARE) {
    group('4. Ask AI', () => {
      const res = http.post(`${BASE}/ask`,
        JSON.stringify({ query: question, ticker, top_k: 5 }),
        { headers: { 'Content-Type': 'application/json' }, timeout: '30s' }
      )
      check(res, { 'ask AI responded': (r) => [200, 429, 503].includes(r.status) })
    })
    sleep(3 + Math.random() * 4)
  }

  // 5. Check alerts page
  group('5. Alerts', () => {
    const res = http.get(`${BASE}/alerts?hours=72`)
    assertOk(res, 'alerts')
  })
  thinkTime(500, 1500)
}

export function handleSummary(data) {
  return {
    'tests/load/k6/results/journey_summary.json': JSON.stringify(data, null, 2),
    stdout: formatSummary(data),
  }
}

function formatSummary(data) {
  const m = data.metrics
  if (!m) return ''
  const p95  = m.http_req_duration?.values?.['p(95)']?.toFixed(0)   ?? 'N/A'
  const rps  = m.http_reqs?.values?.rate?.toFixed(1)                 ?? 'N/A'
  const err  = ((m.http_req_failed?.values?.rate ?? 0) * 100).toFixed(2)
  const vus  = m.vus_max?.values?.max                                ?? 'N/A'
  return `\n  User Journey Results: p95=${p95}ms  rps=${rps}  errors=${err}%  peak_vus=${vus}\n`
}
