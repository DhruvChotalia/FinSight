/**
 * LLM engine load test — validates RAG Q&A under concurrent load.
 * LLM calls are slow; target: p95 < 15s.
 * Tests both /ask and /summarize endpoints.
 * Every request is a real AI call, so this uses the provider's quota. Never run in CI.
 *
 * Run:
 *   k6 run --env LLM_URL=http://localhost:8004 tests/load/k6/llm_load.js
 */
import http from 'k6/http'
import { group, check, sleep } from 'k6'
import { assertOk, assertJsonFields, randomItem, AI_QUESTIONS, TICKERS } from './lib/helpers.js'

const BASE_URL = __ENV.LLM_URL || 'http://localhost:8004'

export const options = {
  scenarios: {
    llm_load: {
      executor:  'constant-vus',
      vus:       5,   // LLM calls are expensive; keep concurrency low
      duration:  '3m',
    },
  },
  thresholds: {
    'http_req_duration{endpoint:ask}':       ['p(95)<15000', 'p(99)<30000'],
    'http_req_duration{endpoint:summarize}': ['p(95)<15000'],
    'http_req_failed':                       ['rate<0.05'],  // 5% allowed (provider rate limits)
  },
}

export default function () {
  const question = randomItem(AI_QUESTIONS)
  const ticker   = randomItem(TICKERS)

  group('ask question', () => {
    const payload = JSON.stringify({
      query:  question,
      ticker: ticker,
      top_k:  5,
    })
    const res = http.post(`${BASE_URL}/ask`, payload, {
      headers: { 'Content-Type': 'application/json' },
      tags:    { endpoint: 'ask' },
      timeout: '30s',
    })
    assertOk(res, 'ask')
    if (res.status === 200) {
      assertJsonFields(res, ['answer', 'citations', 'contextChunksUsed'], 'ask-response')
    }
  })

  sleep(5 + Math.random() * 5)  // pace between LLM calls

  group('summarize company', () => {
    const payload = JSON.stringify({
      ticker:  ticker,
      top_k: 3,
    })
    const res = http.post(`${BASE_URL}/summarize`, payload, {
      headers: { 'Content-Type': 'application/json' },
      tags:    { endpoint: 'summarize' },
      timeout: '30s',
    })
    check(res, { 'summarize status ok': (r) => [200, 404].includes(r.status) })
  })

  sleep(3 + Math.random() * 3)
}

export function handleSummary(data) {
  return {
    'tests/load/k6/results/llm_summary.json': JSON.stringify(data, null, 2),
  }
}
