/**
 * Gateway load test — exercises all API routes under realistic load.
 *
 * Scenarios:
 *   smoke:    1 VU × 1 min  — verify baseline works
 *   load:    50 VU × 5 min  — normal production traffic
 *   stress: 100 VU × 10 min — 2× peak traffic
 *   spike:  200 VU × 30s spike then ramp down
 *
 * Run:
 *   k6 run --env GATEWAY_URL=http://localhost:8000 tests/load/k6/gateway_load.js
 *   k6 run --env GATEWAY_URL=https://api.finsight.yourdomain.com \
 *           --env SCENARIO=stress tests/load/k6/gateway_load.js
 */
import http from 'k6/http'
import { check, group, sleep } from 'k6'
import { assertOk, assertJsonFields, randomItem, thinkTime,
         TICKERS, QUERIES, SLO_THRESHOLDS } from './lib/helpers.js'

const BASE_URL = __ENV.GATEWAY_URL || 'http://localhost:8000'
const SCENARIO = __ENV.SCENARIO || 'load'

export const options = {
  scenarios: {
    smoke: {
      executor: 'constant-vus',
      vus:      1,
      duration: '1m',
      tags:     { scenario: 'smoke' },
      startTime: SCENARIO === 'smoke' ? '0s' : '999999s',
    },
    load: {
      executor: 'ramping-vus',
      stages: [
        { duration: '1m',  target: 50  },
        { duration: '5m',  target: 50  },
        { duration: '30s', target: 0   },
      ],
      tags:      { scenario: 'load' },
      startTime: SCENARIO === 'load' ? '0s' : '999999s',
    },
    stress: {
      executor: 'ramping-vus',
      stages: [
        { duration: '2m',  target: 100 },
        { duration: '8m',  target: 100 },
        { duration: '1m',  target: 0   },
      ],
      tags:      { scenario: 'stress' },
      startTime: SCENARIO === 'stress' ? '0s' : '999999s',
    },
    spike: {
      executor: 'ramping-vus',
      stages: [
        { duration: '10s', target: 200 },
        { duration: '30s', target: 200 },
        { duration: '30s', target: 10  },
        { duration: '30s', target: 0   },
      ],
      tags:      { scenario: 'spike' },
      startTime: SCENARIO === 'spike' ? '0s' : '999999s',
    },
  },
  thresholds: {
    ...SLO_THRESHOLDS,
    'http_req_duration{endpoint:health}': ['p(95)<200'],
    'http_req_duration{endpoint:search}': ['p(95)<3000'],
    'http_req_duration{endpoint:graph}':  ['p(95)<1000'],
  },
}

export default function () {
  const ticker = randomItem(TICKERS)
  const query  = randomItem(QUERIES)

  group('health', () => {
    const res = http.get(`${BASE_URL}/health`, { tags: { endpoint: 'health' } })
    assertOk(res, 'health')
  })
  thinkTime(200, 500)

  group('graph risk profile', () => {
    const res = http.get(`${BASE_URL}/graph/company/${ticker}/risk-profile`,
      { tags: { endpoint: 'graph' } })
    check(res, {
      'risk profile status 200 or 404': (r) => [200, 404].includes(r.status),
    })
  })
  thinkTime(300, 800)

  group('graph stats', () => {
    const res = http.get(`${BASE_URL}/graph/graph/stats`, { tags: { endpoint: 'graph' } })
    assertOk(res, 'graph-stats')
    assertJsonFields(res, ['totalNodes', 'companyCount'], 'stats')
  })
  thinkTime(100, 300)

  group('search', () => {
    const res = http.get(
      `${BASE_URL}/search?q=${encodeURIComponent(query)}&mode=hybrid&top=5`,
      { tags: { endpoint: 'search' } }
    )
    assertOk(res, 'search')
  })
  thinkTime(500, 1500)

  group('alerts', () => {
    const res = http.get(`${BASE_URL}/alerts?hours=24`, { tags: { endpoint: 'alerts' } })
    check(res, { 'alerts status 200': (r) => r.status === 200 })
  })
  thinkTime(200, 600)
}

export function handleSummary(data) {
  return {
    'tests/load/k6/results/gateway_summary.json': JSON.stringify(data, null, 2),
    stdout: textSummary(data, { indent: ' ', enableColors: true }),
  }
}

function textSummary(data, _opts) {
  const m = data.metrics
  if (!m) return 'No metrics captured'
  const p95 = m.http_req_duration?.values?.['p(95)']?.toFixed(0) ?? 'N/A'
  const p99 = m.http_req_duration?.values?.['p(99)']?.toFixed(0) ?? 'N/A'
  const rps = m.http_reqs?.values?.rate?.toFixed(1) ?? 'N/A'
  const err = ((m.http_req_failed?.values?.rate ?? 0) * 100).toFixed(2)
  return [
    '',
    '┌─────────────────────── FinSight Gateway Load Test ───────────────────────┐',
    `│  p95 latency : ${String(p95).padStart(6)} ms                                            │`,
    `│  p99 latency : ${String(p99).padStart(6)} ms                                            │`,
    `│  throughput  : ${String(rps).padStart(6)} req/s                                         │`,
    `│  error rate  : ${String(err).padStart(6)} %                                             │`,
    '└──────────────────────────────────────────────────────────────────────────┘',
    '',
  ].join('\n')
}
