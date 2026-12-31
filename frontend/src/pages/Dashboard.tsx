import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { Activity, Database, FileText, TrendingUp, ArrowRight } from 'lucide-react'
import { ResponsiveContainer,
         AreaChart, Area, XAxis, YAxis, Tooltip, CartesianGrid } from 'recharts'
import { format, isSameDay, subDays } from 'date-fns'
import { fetchCommunities, fetchGraphStats, fetchAlerts, fetchHealth, fetchIndexStats, fetchRiskProfile } from '@/lib/api'
import type { RiskAlert } from '@/lib/api'
import { AlertFeed } from '@/components/ui/AlertFeed'
import { RiskScoreGauge } from '@/components/ui/RiskScoreGauge'
import { useSignalR } from '@/hooks/useSignalR'

const WATCHED = ['AAPL', 'MSFT', 'TSLA', 'JPM', 'GS']

function StatCard({ icon: Icon, label, value, sub, color = 'text-text-accent' }: {
  icon: React.ElementType; label: string; value: string | number; sub?: string; color?: string
}) {
  return (
    <div className="panel p-4">
      <div className="flex items-start justify-between mb-3">
        <span className="stat-label">{label}</span>
        <Icon className={`w-4 h-4 ${color} opacity-70`} />
      </div>
      <div className="stat-value">{typeof value === 'number' ? value.toLocaleString() : value}</div>
      {sub && <p className="text-2xs text-text-muted mt-1">{sub}</p>}
    </div>
  )
}

function RiskCompanyCard({ ticker }: { ticker: string }) {
  const { data, isError } = useQuery({
    queryKey: ['risk-profile', ticker],
    queryFn: () => fetchRiskProfile(ticker),
    retry: false,
  })

  return (
    <Link to={`/company/${ticker}`}
      className="panel p-4 hover:bg-surface-hover hover:border-brand/40 transition-all duration-200 group">
      <div className="flex items-center justify-between mb-3">
        <span className="font-mono font-bold text-sm text-text-primary">{ticker}</span>
        <ArrowRight className="w-3.5 h-3.5 text-text-muted group-hover:text-brand transition-colors" />
      </div>
      {data ? (
        <>
          <div className="flex justify-center mb-3">
            <RiskScoreGauge score={data.riskScore} size="sm" />
          </div>
          <p className="text-2xs text-text-muted text-center -mt-2 mb-2">Illustrative score</p>
          <p className="text-2xs text-text-muted truncate">{data.companyName}</p>
          <div className="mt-2 flex flex-wrap gap-1">
            {data.riskFactors.slice(0, 2).map(f => (
              <span key={f} className="text-2xs bg-surface px-1.5 py-0.5 rounded border border-surface-border text-text-muted">
                {f.length > 18 ? f.slice(0, 18) + '…' : f}
              </span>
            ))}
          </div>
        </>
      ) : isError ? (
        <div className="h-16 flex items-center justify-center text-2xs text-text-muted">Unavailable</div>
      ) : (
        <div className="h-16 flex items-center justify-center">
          <div className="w-5 h-5 border-2 border-brand border-t-transparent rounded-full animate-spin" />
        </div>
      )}
    </Link>
  )
}

function TickerLinks({ tickers }: { tickers: string[] }) {
  return (
    <div className="flex flex-wrap gap-1.5">
      {tickers.map(t => (
        <Link key={t} to={`/company/${t}`}
          className="font-mono text-xs bg-surface px-2 py-1 rounded border border-surface-border text-text-primary hover:border-brand/40 transition-colors">
          {t}
        </Link>
      ))}
    </div>
  )
}

/** Groups found by Louvain community detection in the knowledge graph. */
function RiskCommunities() {
  const { data, isPending } = useQuery({ queryKey: ['communities'], queryFn: fetchCommunities, retry: false })
  const clusters = data?.method === 'louvain' ? data.clusters : []
  const groups = clusters.filter(c => c.companies.length > 1)
  const alone = clusters.filter(c => c.companies.length === 1).flatMap(c => c.companies)

  return (
    <section aria-label="Companies that share risks" className="panel p-4 space-y-3">
      <div>
        <h2 className="text-xs font-semibold text-text-secondary uppercase tracking-widest">Companies That Share Risks</h2>
        <p className="text-2xs text-text-muted mt-1">Grouped by Louvain community detection on the knowledge graph</p>
      </div>
      {clusters.length === 0 && (
        <p className="text-xs text-text-muted">{isPending ? 'Finding groups…' : 'Groups are unavailable right now'}</p>
      )}
      {groups.map((g, i) => (
        <div key={g.clusterId} className="space-y-1.5">
          <p className="text-xs text-text-secondary">Group {i + 1} · {g.companies.length} companies</p>
          <TickerLinks tickers={g.companies} />
        </div>
      ))}
      {alone.length > 0 && (
        <div className="space-y-1.5">
          <p className="text-xs text-text-secondary">Not in a group</p>
          <TickerLinks tickers={alone} />
        </div>
      )}
    </section>
  )
}

/** Alerts per calendar day for the last 7 days, oldest first. */
function alertsPerDay(alerts: RiskAlert[]) {
  const today = new Date()
  return Array.from({ length: 7 }, (_, i) => {
    const day = subDays(today, 6 - i)
    return { t: format(day, 'EEE'), alerts: alerts.filter(a => isSameDay(new Date(a.detectedAt), day)).length }
  })
}

function SystemStatus() {
  const { data, isError } = useQuery({ queryKey: ['health'], queryFn: fetchHealth, refetchInterval: 60_000 })
  const states = Object.values(data?.services ?? {})
  const up = states.filter(s => s === 'ok').length
  const ok = states.length > 0 && up === states.length
  const label = isError ? 'STATUS UNAVAILABLE'
    : !data ? 'CHECKING SERVICES'
    : `${up} OF ${states.length} SERVICES RESPONDING`

  return (
    <div className={`flex items-center gap-2 text-2xs font-mono ${ok ? 'text-risk-low' : 'text-risk-elevated'}`}>
      <span className={`w-1.5 h-1.5 rounded-full animate-pulse-slow ${ok ? 'bg-risk-low' : 'bg-risk-elevated'}`} />
      {label}
    </div>
  )
}

export default function Dashboard() {
  useSignalR()

  const { data: stats  } = useQuery({ queryKey: ['graph-stats'],  queryFn: fetchGraphStats, refetchInterval: 60_000 })
  const { data: alerts } = useQuery({ queryKey: ['alerts'],       queryFn: () => fetchAlerts({ hours: 24 }) })
  const { data: weekAlerts } = useQuery({ queryKey: ['alerts', 'week'], queryFn: () => fetchAlerts({ hours: 168 }) })
  const { data: index  } = useQuery({ queryKey: ['index-stats'],  queryFn: fetchIndexStats })

  return (
    <div className="flex-1 overflow-y-auto p-4 space-y-4 animate-fade-in">

      {/* Page title */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-lg font-semibold text-text-primary">Platform Overview</h1>
          <p className="text-xs text-text-muted mt-0.5">Demo dataset · Risk scores are illustrative, not calculated</p>
        </div>
        <SystemStatus />
      </div>

      {/* KPI strip */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        <StatCard icon={Activity}   label="Knowledge Graph Nodes"  value={stats?.totalNodes ?? '—'}          sub={`${stats?.totalRelationships?.toLocaleString() ?? 0} relationships`} />
        <StatCard icon={Database}   label="Indexed Chunks"         value={index?.chunkCount ?? '—'}          sub={index?.status === 'not_configured' ? 'Document search not connected' : 'Document search'} />
        <StatCard icon={FileText}   label="Companies Tracked"      value={stats?.companyCount ?? '—'}        sub={`${stats?.riskFactorCount ?? 0} risk factors mapped`} />
        <StatCard icon={TrendingUp} label="Alerts (24h)"           value={alerts?.length ?? 0}               sub="live from agent scan" color="text-risk-critical" />
      </div>

      {/* Main grid */}
      <div className="grid grid-cols-1 xl:grid-cols-3 gap-4">

        {/* Company risk strip */}
        <div className="xl:col-span-2 space-y-3">
          <h2 className="text-xs font-semibold text-text-secondary uppercase tracking-widest">Watched Companies</h2>
          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-3">
            {WATCHED.map(t => <RiskCompanyCard key={t} ticker={t} />)}
          </div>

          {/* Activity chart */}
          <div className="panel p-4">
            <h2 className="text-xs font-semibold text-text-secondary uppercase tracking-widest mb-4">
              7-Day Alert Activity
            </h2>
            <ResponsiveContainer width="100%" height={160}>
              <AreaChart data={alertsPerDay(weekAlerts ?? [])} margin={{ top: 0, right: 0, bottom: 0, left: -20 }}>
                <defs>
                  <linearGradient id="alertGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%"  stopColor="#ef4444" stopOpacity={0.3} />
                    <stop offset="95%" stopColor="#ef4444" stopOpacity={0}   />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e3a5f" />
                <XAxis dataKey="t" tick={{ fill: '#475569', fontSize: 11, fontFamily: 'JetBrains Mono' }} axisLine={false} tickLine={false} />
                <YAxis allowDecimals={false} tick={{ fill: '#475569', fontSize: 11, fontFamily: 'JetBrains Mono' }} axisLine={false} tickLine={false} />
                <Tooltip
                  contentStyle={{ background: '#0d1424', border: '1px solid #1e3a5f', borderRadius: 6, fontSize: 12 }}
                  labelStyle={{ color: '#94a3b8' }}
                />
                <Area type="monotone" dataKey="alerts" stroke="#ef4444" strokeWidth={1.5} fill="url(#alertGrad)" name="Alerts" />
              </AreaChart>
            </ResponsiveContainer>
          </div>

          <RiskCommunities />
        </div>

        {/* Live alert feed */}
        <div className="panel flex flex-col">
          <div className="flex items-center justify-between px-3 py-3 border-b border-surface-border">
            <h2 className="text-xs font-semibold text-text-secondary uppercase tracking-widest">Live Alerts</h2>
            <Link to="/alerts" className="text-2xs text-brand hover:text-brand-glow transition-colors font-mono">
              View all →
            </Link>
          </div>
          <AlertFeed initialAlerts={alerts ?? []} maxHeight="max-h-[520px]" latestOnly />
        </div>
      </div>
    </div>
  )
}
