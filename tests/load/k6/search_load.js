/**
 * Search service load test. Uses keyword search by default; hybrid and vector search
 * turn every query into an embedding, which uses the AI provider's quota. To include them:
 *   --env MODES=keyword,hybrid,vector
 *
 * Run:
 *   k6 run --env RETRIEVAL_URL=http://localhost:8003 tests/load/k6/search_load.js
 */
import http from 'k6/http'
import { group, check } from 'k6'
import { assertOk, randomItem, thinkTime, QUERIES, TICKERS, SLO_THRESHOLDS } from './lib/helpers.js'

const BASE_URL = __ENV.RETRIEVAL_URL || 'http://localhost:8003'

export const options = {
  scenarios: {
    search_load: {
      executor:  'ramping-vus',
      stages: [
        { duration: '30s', target: 20  },
        { duration: '3m',  target: 20  },
        { duration: '30s', target: 0   },
      ],
    },
  },
  thresholds: {
    ...SLO_THRESHOLDS,
    'http_req_duration{mode:hybrid}':  ['p(95)<3000'],
    'http_req_duration{mode:vector}':  ['p(95)<3000'],
    'http_req_duration{mode:keyword}': ['p(95)<1000'],
  },
}

const MODES = (__ENV.MODES || 'keyword').split(',')

export default function () {
  const query  = randomItem(QUERIES)
  const ticker = randomItem(TICKERS)
  const mode   = randomItem(MODES)

  group('search by mode', () => {
    const url = `${BASE_URL}/search?q=${encodeURIComponent(query)}&mode=${mode}&top=10`
    const res = http.get(url, { tags: { mode } })
    assertOk(res, `search-${mode}`)

    if (res.status === 200) {
      let body
      try { body = JSON.parse(res.body) } catch { return }
      check(body, {
        'results is array':       (b) => Array.isArray(b.results),
        'has totalCount':         (b) => typeof b.totalCount === 'number',
        'searchMode matches':     (b) => b.searchMode === mode,
      })
    }
  })
  thinkTime(300, 1000)

  group('ticker-filtered search', () => {
    const url = `${BASE_URL}/search?q=risk&mode=keyword&ticker=${ticker}&top=5`
    const res = http.get(url, { tags: { mode: 'keyword' } })
    check(res, { 'filtered search status ok': (r) => [200, 404].includes(r.status) })
  })
  thinkTime(200, 600)

  group('index stats', () => {
    const res = http.get(`${BASE_URL}/index/stats`)
    assertOk(res, 'index-stats')
  })
  thinkTime(100, 300)
}

export function handleSummary(data) {
  return {
    'tests/load/k6/results/search_summary.json': JSON.stringify(data, null, 2),
  }
}
