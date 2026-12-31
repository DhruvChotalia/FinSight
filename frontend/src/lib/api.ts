import axios from 'axios'

export const api = axios.create({
  baseURL: '/api',
  timeout: 30_000,
  headers: { 'Content-Type': 'application/json' },
})

// ── Types ─────────────────────────────────────────────────────────────────────

export interface RiskProfile {
  ticker: string
  companyName: string
  riskScore: number
  riskFactors: string[]
  regulatoryExposures: string[]
  associatedPersons: string[]
  documentCount: number
}

export interface RiskEvidence {
  risk: string
  quote: string
  publishedAt: string | null
  url: string | null
}

export interface NewsItem {
  headline: string
  sentiment: 'Bearish' | 'Bullish' | 'Neutral' | null
  publishedAt: string | null
  url: string | null
}

export interface CompanyPrice {
  close: number
  changePercent: number
  tradingDay: string
}

export interface CompanyConnection {
  ticker: string
  name: string
  sharedRiskFactors: string[]
  connectionStrength: number
}

export interface SearchResult {
  chunkId: string
  eventId: string
  content: string
  score: number
  ticker: string | null
  sourceType: string
  publishedAt: string | null
  url: string | null
  entities: string[]
  searchMode: string
}

export interface SearchResponse {
  query: string
  results: SearchResult[]
  totalCount: number
  searchMode: string
}

export interface LLMAnswer {
  query: string
  answer: string
  citations: Array<{
    chunkId: string
    sourceType: string
    publishedAt: string | null
    url: string | null
    snippet: string
  }>
  ticker: string | null
  model: string
  contextChunksUsed: number
  tokensUsed: number | null
  cached?: boolean
}

export interface RiskAlert {
  id: string
  ticker: string
  companyName: string
  alertType: string
  summary: string
  riskScore: number
  riskFactors: string[]
  detectedAt: string
  teamsNotified: boolean
}

export interface GraphStats {
  totalNodes: number
  totalRelationships: number
  companyCount: number
  personCount: number
  riskFactorCount: number
  documentCount: number
}

export interface Communities {
  method: 'louvain' | 'shared-risk'
  clusters: Array<{ clusterId: number; companies: string[] }>
}

// ── API calls ─────────────────────────────────────────────────────────────────

export const fetchRiskProfile = (ticker: string) =>
  api.get<RiskProfile>(`/graph/company/${ticker}/risk-profile`).then(r => r.data)

export const fetchRiskEvidence = (ticker: string) =>
  api.get<RiskEvidence[]>(`/graph/company/${ticker}/risk-evidence`).then(r => r.data)

export const fetchNews = (ticker: string) =>
  api.get<NewsItem[]>(`/graph/company/${ticker}/news`).then(r => r.data)

export const fetchPrice = (ticker: string) =>
  api.get<CompanyPrice | null>(`/graph/company/${ticker}/price`).then(r => r.data)

export const fetchConnections = (ticker: string) =>
  api.get<{ ticker: string; connections: CompanyConnection[] }>(
    `/graph/company/${ticker}/connections`
  ).then(r => r.data)

export const fetchGraphStats = () =>
  api.get<GraphStats>('/graph/stats').then(r => r.data)

export const fetchCommunities = () =>
  api.get<Communities>('/graph/communities').then(r => r.data)

export const searchDocuments = (params: {
  q: string; mode?: string; ticker?: string; top?: number
}) =>
  api.get<SearchResponse>('/retrieval/search', { params }).then(r => r.data)

export const askQuestion = (payload: {
  query: string; ticker?: string; top_k?: number
}) =>
  api.post<LLMAnswer>('/llm/ask', payload, { timeout: 65_000 })   // just over the gateway's 60 s limit
    .then(r => r.data)

export const fetchAlerts = (params?: { hours?: number; ticker?: string }) =>
  api.get<RiskAlert[]>('/alerts', { params }).then(r => r.data)

export const fetchIndexStats = () =>
  api.get<{ indexName: string; chunkCount: number; status: 'ok' | 'not_configured' }>(
    '/retrieval/index/stats'
  ).then(r => r.data)

export const fetchHealth = () =>
  api.get<{ status: string; services: Record<string, string> }>('/health').then(r => r.data)
