/**
 * Playwright API mock fixtures.
 * Mocks all backend API calls so E2E tests run without live services.
 * Tests focus on UI behavior and routing — not API correctness (that's integration tests).
 */
import { Page, Route } from '@playwright/test'

export const MOCK_GRAPH_STATS = {
  totalNodes:         1842,
  totalRelationships: 4291,
  companyCount:       47,
  riskFactorCount:    128,
  regulatorCount:     12,
  documentCount:      392,
}

export const MOCK_RISK_PROFILE = (ticker: string) => ({
  ticker,
  companyName:          `${ticker} Corp`,
  riskScore:            6.8,
  riskFactors:          ['regulatory risk', 'credit risk', 'market volatility'],
  regulatoryExposures:  ['SEC', 'FTC'],
  documentCount:        14,
  lastUpdated:          new Date().toISOString(),
})

export const MOCK_CONNECTIONS = (ticker: string) => ({
  ticker,
  connections: [
    { ticker: 'MSFT', sharedRiskFactors: ['regulatory risk'], connectionStrength: 0.72 },
    { ticker: 'GOOGL', sharedRiskFactors: ['market volatility', 'regulatory risk'], connectionStrength: 0.61 },
  ],
})

export const MOCK_SEARCH_RESULTS = {
  results: [
    {
      chunkId:     'chunk-001',
      content:     'Apple Inc faces significant regulatory risk from the SEC.',
      ticker:      'AAPL',
      sourceType:  'sec_edgar',
      score:       0.92,
      entities:    ['Apple Inc', 'SEC', 'regulatory risk'],
      publishedAt: '2024-11-01T00:00:00Z',
      url:         null,
    },
    {
      chunkId:    'chunk-002',
      content:    'JPMorgan disclosed credit risk and liquidity risk in Q4.',
      ticker:     'JPM',
      sourceType: 'news',
      score:      0.85,
      entities:   ['JPMorgan', 'credit risk', 'liquidity risk'],
      publishedAt: '2024-10-15T00:00:00Z',
      url:        null,
    },
  ],
  totalCount: 2,
  searchMode: 'hybrid',
}

export const MOCK_NEWS = [
  { headline: 'Shares jump after strong quarter', sentiment: 'Bullish', publishedAt: '2026-12-30T10:00:00Z', url: 'https://news.test/1' },
  { headline: 'Article saved while the model was off', sentiment: null, publishedAt: '2026-12-29T10:00:00Z', url: 'https://news.test/2' },
]

export const MOCK_LLM_ANSWER = {
  answer: 'Apple faces regulatory risk primarily from the SEC and FTC related to antitrust. Additionally, credit risk and market volatility are cited in their 10-K filings.',
  citations: [
    {
      chunkId:     'chunk-001',
      snippet:     'Apple Inc faces significant regulatory risk from the SEC.',
      sourceType:  'sec_edgar',
      publishedAt: '2024-11-01T00:00:00Z',
      url:         null,
    },
  ],
  contextChunksUsed: 5,
  model:             'llama-3.2-3b-instruct',
  tokensUsed:        312,
}

export const MOCK_ALERTS = [
  {
    id:         'alert-001',
    ticker:     'AAPL',
    alertType:  'HIGH_RISK',
    riskScore:  8.2,
    summary:    'SEC investigation opened — regulatory risk elevated to critical.',
    riskFactors: ['regulatory risk', 'SEC probe'],
    detectedAt: new Date(Date.now() - 1800_000).toISOString(),
  },
  {
    id:         'alert-002',
    ticker:     'JPM',
    alertType:  'ELEVATED_RISK',
    riskScore:  5.9,
    summary:    'Credit risk indicators rising in consumer lending portfolio.',
    riskFactors: ['credit risk'],
    detectedAt: new Date(Date.now() - 7200_000).toISOString(),
  },
]

/**
 * Installs all API mocks on a Playwright page.
 * Patterns include /api so they don't also catch the pages /search, /alerts and /ask.
 */
export async function mockAllAPIs(page: Page): Promise<void> {
  // Graph stats
  await page.route('**/api/graph/stats', (route: Route) =>
    route.fulfill({ json: MOCK_GRAPH_STATS }))

  // Companies grouped by shared risks
  await page.route('**/api/graph/communities', (route: Route) =>
    route.fulfill({ json: { method: 'louvain', clusters: [
      { clusterId: 1, companies: ['AAPL', 'JPM', 'MSFT'] },
      { clusterId: 9, companies: ['BAC'] },
    ] } }))

  // Risk profile — any ticker
  await page.route('**/api/graph/company/*/risk-profile', (route: Route) => {
    const ticker = route.request().url().split('/company/')[1]?.split('/')[0] ?? 'AAPL'
    route.fulfill({ json: MOCK_RISK_PROFILE(ticker) })
  })

  // Risk evidence
  await page.route('**/api/graph/company/*/risk-evidence', (route: Route) => {
    route.fulfill({ json: [] })
  })

  // News
  await page.route('**/api/graph/company/*/news', (route: Route) => {
    route.fulfill({ json: MOCK_NEWS })
  })

  // Closing price
  await page.route('**/api/graph/company/*/price', (route: Route) => {
    route.fulfill({ json: { close: 308.22, changePercent: -0.9544, tradingDay: '2026-12-30' } })
  })

  // Connections
  await page.route('**/api/graph/company/*/connections', (route: Route) => {
    const ticker = route.request().url().split('/company/')[1]?.split('/')[0] ?? 'AAPL'
    route.fulfill({ json: MOCK_CONNECTIONS(ticker) })
  })

  // Search
  await page.route('**/api/retrieval/search**', (route: Route) =>
    route.fulfill({ json: MOCK_SEARCH_RESULTS }))

  // Alerts
  await page.route('**/api/alerts**', (route: Route) =>
    route.fulfill({ json: MOCK_ALERTS }))

  // Ask AI
  await page.route('**/api/llm/ask', (route: Route) =>
    route.fulfill({ json: MOCK_LLM_ANSWER }))

  // Index stats
  await page.route('**/api/retrieval/index/stats', (route: Route) =>
    route.fulfill({ json: { chunkCount: 1200, indexName: 'finsight-docs', status: 'ok' } }))

  // Service health
  await page.route('**/api/health', (route: Route) =>
    route.fulfill({ json: { status: 'ok', services: { nlp: 'ok', graph: 'ok' } } }))

  // No live SignalR hub in these tests
  await page.route('**/hubs/**', (route: Route) => route.abort())
}
