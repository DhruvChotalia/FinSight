import { useParams, Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { ArrowLeft, Building2, AlertTriangle, Users, Scale, Quote, Newspaper } from 'lucide-react'
import { RadarChart, Radar, PolarGrid, PolarAngleAxis, PolarRadiusAxis, ResponsiveContainer, Tooltip } from 'recharts'
import { fetchRiskProfile, fetchRiskEvidence, fetchConnections, fetchNews, fetchPrice } from '@/lib/api'
import { RiskScoreGauge } from '@/components/ui/RiskScoreGauge'

const SENTIMENT_COLOR = { Bullish: 'text-risk-low', Bearish: 'text-risk-high', Neutral: 'text-text-muted' }

export default function CompanyDetail() {
  const { ticker = '' } = useParams<{ ticker: string }>()
  const sym = ticker.toUpperCase()

  const { data: profile, isLoading } = useQuery({
    queryKey: ['risk-profile', sym],
    queryFn: () => fetchRiskProfile(sym),
  })

  const { data: connections } = useQuery({
    queryKey: ['connections', sym],
    queryFn: () => fetchConnections(sym),
    enabled: !!profile,
  })

  const { data: evidence } = useQuery({
    queryKey: ['risk-evidence', sym],
    queryFn: () => fetchRiskEvidence(sym),
    enabled: !!profile,
  })

  const { data: news } = useQuery({
    queryKey: ['news', sym],
    queryFn: () => fetchNews(sym),
    enabled: !!profile,
  })

  const { data: price } = useQuery({
    queryKey: ['price', sym],
    queryFn: () => fetchPrice(sym),
    enabled: !!profile,
  })

  // Radar data from risk factors (top 6)
  const radarData = profile?.riskFactors.slice(0, 6).map((f, i) => ({
    factor: f.length > 16 ? f.slice(0, 16) + '…' : f,
    // Made-up weight: the graph doesn't store one
    weight: Math.max(2, 10 - i * 1.2),
  })) ?? []

  if (isLoading) {
    return (
      <div className="flex-1 flex items-center justify-center">
        <div className="w-8 h-8 border-2 border-brand border-t-transparent rounded-full animate-spin" />
      </div>
    )
  }

  if (!profile) {
    return (
      <div className="flex-1 flex flex-col items-center justify-center gap-4">
        <Building2 className="w-12 h-12 text-text-muted opacity-30" />
        <p className="text-text-secondary">No data found for <span className="font-mono">{sym}</span></p>
        <Link to="/" className="btn-ghost">← Back to Overview</Link>
      </div>
    )
  }

  return (
    <div className="flex-1 overflow-y-auto p-4 space-y-4 animate-fade-in">

      {/* Header */}
      <div className="flex items-center gap-4">
        <Link to="/" className="btn-ghost text-xs flex items-center gap-1.5 px-2 py-1.5">
          <ArrowLeft className="w-3.5 h-3.5" /> Back
        </Link>
        <div>
          <div className="flex items-center gap-3">
            <h1 className="text-xl font-bold font-mono text-text-primary">{sym}</h1>
            <span className="text-sm text-text-secondary">{profile.companyName}</span>
          </div>
          <p className="text-xs text-text-muted">{profile.documentCount} documents indexed</p>
        </div>
        {price && (
          <div className="ml-auto text-right">
            <p className="font-mono text-lg text-text-primary">
              ${price.close.toFixed(2)}{' '}
              <span className={`text-xs ${price.changePercent < 0 ? 'text-risk-high' : 'text-risk-low'}`}>
                {price.changePercent < 0 ? '▼' : '▲'} {Math.abs(price.changePercent).toFixed(2)}%
              </span>
            </p>
            <p className="text-2xs text-text-muted">Close on {price.tradingDay}</p>
          </div>
        )}
      </div>

      {/* Top metrics */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">

        {/* Risk gauge */}
        <div className="panel p-6 flex flex-col items-center justify-center gap-2">
          <span className="stat-label mb-2">Risk Score (Illustrative)</span>
          <RiskScoreGauge score={profile.riskScore} size="lg" />
          <p className="text-xs text-text-muted text-center mt-1">
            Made up for the demo, not calculated
          </p>
        </div>

        {/* Risk factor radar */}
        <div className="panel p-4 md:col-span-2">
          <h2 className="stat-label mb-3">Risk Factor Radar (Illustrative Weights)</h2>
          {radarData.length > 0 ? (
            <ResponsiveContainer width="100%" height={200}>
              <RadarChart data={radarData} margin={{ top: 10, right: 30, bottom: 10, left: 30 }}>
                <PolarGrid stroke="#1e3a5f" />
                <PolarAngleAxis dataKey="factor" tick={{ fill: '#94a3b8', fontSize: 10, fontFamily: 'JetBrains Mono' }} />
                <PolarRadiusAxis domain={[0, 10]} tick={false} axisLine={false} />
                <Radar dataKey="weight" stroke="#2563eb" fill="#2563eb" fillOpacity={0.2} strokeWidth={1.5} />
                <Tooltip
                  contentStyle={{ background: '#0d1424', border: '1px solid #1e3a5f', borderRadius: 6, fontSize: 12 }}
                />
              </RadarChart>
            </ResponsiveContainer>
          ) : (
            <div className="h-48 flex items-center justify-center text-text-muted text-sm">
              No risk factor data available
            </div>
          )}
        </div>
      </div>

      {/* Detail panels */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">

        {/* Risk factors */}
        <div className="panel p-4">
          <div className="flex items-center gap-2 mb-3">
            <AlertTriangle className="w-3.5 h-3.5 text-risk-high" />
            <h2 className="stat-label">Risk Factors ({profile.riskFactors.length})</h2>
          </div>
          <div className="space-y-1.5">
            {profile.riskFactors.length > 0 ? profile.riskFactors.map((f, i) => (
              <div key={f} className="flex items-center gap-2 text-xs">
                <span className="font-mono text-text-muted text-2xs w-4">{String(i + 1).padStart(2, '0')}</span>
                <span className="text-text-secondary">{f}</span>
              </div>
            )) : <p className="text-xs text-text-muted">None recorded</p>}
          </div>
        </div>

        {/* Regulatory exposures */}
        <div className="panel p-4">
          <div className="flex items-center gap-2 mb-3">
            <Scale className="w-3.5 h-3.5 text-risk-elevated" />
            <h2 className="stat-label">Regulators ({profile.regulatoryExposures.length})</h2>
          </div>
          <div className="space-y-1.5">
            {profile.regulatoryExposures.length > 0 ? profile.regulatoryExposures.map(r => (
              <div key={r} className="text-xs py-1 px-2 bg-surface-elevated rounded border border-surface-border font-mono text-text-secondary">
                {r}
              </div>
            )) : <p className="text-xs text-text-muted">None recorded</p>}
          </div>
        </div>

        {/* Connected peers */}
        <div className="panel p-4">
          <div className="flex items-center gap-2 mb-3">
            <Users className="w-3.5 h-3.5 text-brand" />
            <h2 className="stat-label">Risk Peers</h2>
          </div>
          <div className="space-y-2">
            {connections?.connections.slice(0, 6).map(c => (
              <Link key={c.ticker} to={`/company/${c.ticker}`}
                className="flex items-center justify-between text-xs hover:text-brand transition-colors group">
                <span className="font-mono font-semibold text-text-primary group-hover:text-brand">{c.ticker}</span>
                <span className="text-text-muted text-2xs">{c.sharedRiskFactors.length} shared risks</span>
              </Link>
            )) ?? <p className="text-xs text-text-muted">Loading…</p>}
          </div>
        </div>
      </div>

      {/* Headlines, labelled by our own fine-tuned model */}
      {news && news.length > 0 && (
        <div className="panel p-4">
          <div className="flex items-center gap-2 mb-3">
            <Newspaper className="w-3.5 h-3.5 text-brand" />
            <h2 className="stat-label">Latest News ({news.length})</h2>
          </div>
          <div className="space-y-2">
            {news.map(n => (
              <div key={n.url ?? n.headline} className="flex items-start gap-3 text-xs">
                <span className={`font-mono w-16 shrink-0 ${n.sentiment ? SENTIMENT_COLOR[n.sentiment] : 'text-text-muted'}`}>
                  {n.sentiment ?? 'No label'}
                </span>
                {n.url ? (
                  <a href={n.url} target="_blank" rel="noreferrer" className="text-text-secondary hover:text-brand">{n.headline}</a>
                ) : <span className="text-text-secondary">{n.headline}</span>}
                <span className="ml-auto shrink-0 text-2xs text-text-muted">{n.publishedAt?.slice(0, 10)}</span>
              </div>
            ))}
          </div>
          <p className="text-2xs text-text-muted mt-3">
            Labelled by FinSight's fine-tuned Llama 3.2 3B from the headline only. Not investment advice.
          </p>
        </div>
      )}

      {/* Sentences from the company's own filing that back each risk */}
      {evidence && evidence.length > 0 && (
        <div className="panel p-4">
          <div className="flex items-center gap-2 mb-3">
            <Quote className="w-3.5 h-3.5 text-brand" />
            <h2 className="stat-label">Risks in its 10-K, in its own words ({evidence.length})</h2>
          </div>
          <div className="space-y-3">
            {evidence.map(e => (
              <div key={`${e.risk}-${e.quote}`} className="text-xs">
                <p className="font-semibold text-text-primary">{e.risk}</p>
                <p className="text-text-secondary">“{e.quote}”</p>
                {e.url && (
                  <a href={e.url} target="_blank" rel="noreferrer" className="text-2xs text-brand hover:underline">
                    10-K filed {e.publishedAt}
                  </a>
                )}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
