/**
 * Shared helpers for all k6 load test scripts.
 * Provides assertion wrappers, random data generators, and SLO definitions.
 */
import { check, sleep } from 'k6'
import { Rate, Trend, Counter } from 'k6/metrics'

export const errorRate    = new Rate('errors')
export const latencyTrend = new Trend('request_latency_ms', true)
export const requestCount = new Counter('total_requests')

// SLO thresholds used across all scenarios
export const SLO_THRESHOLDS = {
  http_req_duration: ['p(95)<2000', 'p(99)<5000'],
  http_req_failed:   ['rate<0.01'],   // < 1% error rate
  errors:            ['rate<0.01'],
}

/** Assert a response meets basic health criteria and record metrics. */
export function assertOk(res, label) {
  const ok = check(res, {
    [`${label} status 200`]:  (r) => r.status === 200,
    [`${label} has body`]:    (r) => r.body && r.body.length > 0,
    [`${label} not too slow`]:(r) => r.timings.duration < 5000,
  })
  errorRate.add(!ok)
  latencyTrend.add(res.timings.duration)
  requestCount.add(1)
  return ok
}

/** Assert JSON response contains expected fields. */
export function assertJsonFields(res, fields, label) {
  let body
  try { body = JSON.parse(res.body) } catch { return false }
  return check(body, Object.fromEntries(
    fields.map(f => [`${label} has ${f}`, (b) => b[f] !== undefined])
  ))
}

export const TICKERS    = ['AAPL', 'MSFT', 'TSLA', 'JPM', 'GS', 'AMZN', 'NVDA']   // companies with a filing loaded
export const QUERIES    = [
  'regulatory risk', 'credit risk', 'SEC investigation',
  'liquidity risk', 'earnings guidance', 'antitrust probe',
  'market volatility', 'operational risk',
]
export const AI_QUESTIONS = [
  'What are the top risk factors for Apple?',
  'How is JPMorgan exposed to credit risk?',
  'Which companies face SEC investigations?',
  'Compare Tesla and Ford regulatory exposures',
  'What is Goldman Sachs liquidity position?',
]

export function randomItem(arr) {
  return arr[Math.floor(Math.random() * arr.length)]
}

export function thinkTime(minMs = 500, maxMs = 2000) {
  sleep((minMs + Math.random() * (maxMs - minMs)) / 1000)
}
