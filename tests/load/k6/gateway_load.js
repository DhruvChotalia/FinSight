/**
 * Gateway load test: read-only traffic through the gateway. Uses keyword search,
 * so it makes no AI calls.
 *
 * Scenarios (choose one with SCENARIO):
 *   smoke:   1 user  for 30 s    does everything answer?
 *   ci:     20 users for 2 min   runs on every deploy to the test Kubernetes cluster
 *   load:   50 users for 6.5 min
 *   stress: 100 users for 11 min
 *   spike:  jumps to 200 users
 *
 * Run from the repository root:
 *   k6 run --env SCENARIO=smoke tests/load/k6/gateway_load.js
 *
 * k6 exits with an error if any threshold below is missed.
 */
import http from 'k6/http'
import { fail, group } from 'k6'
import { assertOk, assertJsonFields, randomItem, thinkTime,
         TICKERS, QUERIES, SLO_THRESHOLDS } from './lib/helpers.js'

const BASE_URL = __ENV.GATEWAY_URL || 'http://localhost:8000'
const SCENARIO = __ENV.SCENARIO || 'smoke'

const ramp = (...stages) => ({
  executor: 'ramping-vus',
  stages: stages.map(([duration, target]) => ({ duration, target })),
})

const SCENARIOS = {
  smoke:  { executor: 'constant-vus', vus: 1, duration: '30s' },
  ci:     ramp(['20s', 20], ['90s', 20], ['10s', 0]),
  load:   ramp(['1m', 50], ['5m', 50], ['30s', 0]),
  stress: ramp(['2m', 100], ['8m', 100], ['1m', 0]),
  spike:  ramp(['10s', 200], ['30s', 200], ['30s', 10], ['30s', 0]),
}
if (!SCENARIOS[SCENARIO]) throw new Error(`Unknown SCENARIO "${SCENARIO}"`)

export const options = {
  scenarios: { [SCENARIO]: SCENARIOS[SCENARIO] },
  summaryTrendStats: ['avg', 'med', 'p(95)', 'p(99)', 'max'],
  thresholds: {
    ...SLO_THRESHOLDS,
    checks: ['rate>0.99'],
    // /health asks all six backend services, so it is slower than a plain ping
    'http_req_duration{endpoint:health}': ['p(95)<1000'],
    'http_req_duration{endpoint:graph}':  ['p(95)<1000'],
    'http_req_duration{endpoint:search}': ['p(95)<1000'],
    'http_req_duration{endpoint:alerts}': ['p(95)<1000'],
  },
}

// Only ask for companies that are in the graph, so that any 404 later is a real failure
export function setup() {
  const known = TICKERS.filter((ticker) => http.get(`${BASE_URL}/graph/company/${ticker}/risk-profile`, {
    responseCallback: http.expectedStatuses(200, 404),
  }).status === 200)
  if (known.length === 0) fail('No known company is in the graph: load some filings first')
  // Warm up: the first request to each service opens its database connections
  for (const path of ['/health', '/graph/stats', '/search?q=risk&mode=keyword', '/alerts?hours=24']) http.get(`${BASE_URL}${path}`)
  return { known }
}

function get(path, endpoint) {
  const res = http.get(`${BASE_URL}${path}`, { tags: { endpoint, name: endpoint } })
  assertOk(res, endpoint)
  return res
}

export default function ({ known }) {
  group('health', () => {
    assertJsonFields(get('/health', 'health'), ['status', 'services'], 'health')
  })
  thinkTime(200, 500)

  group('graph', () => {
    assertJsonFields(get(`/graph/company/${randomItem(known)}/risk-profile`, 'graph'), ['riskFactors', 'documentCount'], 'risk profile')
    assertJsonFields(get('/graph/stats', 'graph'), ['totalNodes', 'companyCount'], 'stats')
  })
  thinkTime(300, 800)

  group('search', () => {
    assertJsonFields(get(`/search?q=${encodeURIComponent(randomItem(QUERIES))}&mode=keyword&top=5`, 'search'), ['results', 'totalCount'], 'search')
  })
  thinkTime(500, 1500)

  group('alerts', () => get('/alerts?hours=24', 'alerts'))
  thinkTime(200, 600)
}

export function handleSummary(data) {
  const m = data.metrics
  const ms = (metric, stat) => (metric ? `${metric.values[stat].toFixed(0)} ms` : 'n/a')
  const lines = ['', `FinSight gateway load test: ${SCENARIO}`]
  for (const endpoint of ['health', 'graph', 'search', 'alerts']) {
    const t = m[`http_req_duration{endpoint:${endpoint}}`]
    lines.push(`  ${endpoint.padEnd(8)} median ${ms(t, 'med').padStart(8)}   p95 ${ms(t, 'p(95)').padStart(8)}`)
  }
  lines.push(
    `  all      median ${ms(m.http_req_duration, 'med').padStart(8)}   p95 ${ms(m.http_req_duration, 'p(95)').padStart(8)}   p99 ${ms(m.http_req_duration, 'p(99)')}`,
    `  ${m.http_reqs.values.count} requests, ${m.http_reqs.values.rate.toFixed(1)} per second, up to ${m.vus_max.values.max} users`,
    `  failed requests: ${(m.http_req_failed.values.rate * 100).toFixed(2)}%   checks passed: ${(m.checks.values.rate * 100).toFixed(2)}%`,
  )
  const missed = Object.entries(m).flatMap(([name, metric]) =>
    Object.entries(metric.thresholds || {}).filter(([, t]) => !t.ok).map(([rule]) => `${name} ${rule}`))
  lines.push(missed.length ? `  MISSED: ${missed.join('; ')}` : '  All thresholds met', '')
  return {
    stdout: lines.join('\n'),
    'tests/load/k6/results/gateway_summary.json': JSON.stringify(data, null, 2),
  }
}
