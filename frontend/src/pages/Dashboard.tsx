import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { Activity, Database, FileText, TrendingUp, ArrowRight } from 'lucide-react'
import { RadarChart, Radar, PolarGrid, PolarAngleAxis, ResponsiveContainer,
         AreaChart, Area, XAxis, YAxis, Tooltip, CartesianGrid } from 'recharts'
import { fetchGraphStats, fetchAlerts, fetchIndexStats, fetchRiskProfile } from '@/lib/api'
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
  const { data } = useQuery({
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
          <p className="text-2xs text-text-muted truncate">{data.companyName}</p>
          <div className="mt-2 flex flex-wrap gap-1">
            {data.riskFactors.slice(0, 2).map(f => (
              <span key={f} className="text-2xs bg-surface px-1.5 py-0.5 rounded border border-surface-border text-text-muted">
                {f.length > 18 ? f.slice(0, 18) + '…' : f}
              </span>
            ))}
          </div>
        </>
      ) : (
        <div className="h-16 flex items-center justify-center">
          <div className="w-5 h-5 border-2 border-brand border-t-transparent rounded-full animate-spin" />
        </div>
      )}
    </Link>
  )
}

// Sparkline-style activity data (last 7 periods)
const ACTIVITY_DATA = [
  { t: 'Mon', alerts: 2, docs: 14 },
  { t: 'Tue', alerts: 5, docs: 22 },
  { t: 'Wed', alerts: 1, docs: 18 },
  { t: 'Thu', alerts: 8, docs: 31 },
  { t: 'Fri', alerts: 3, docs: 25 },
  { t: 'Sat', alerts: 1, docs: 9  },
  { t: 'Sun', alerts: 4, docs: 17 },
]

export default function Dashboard() {
  useSignalR()

  const { data: stats  } = useQuery({ queryKey: ['graph-stats'],  queryFn: fetchGraphStats, refetchInterval: 60_000 })
  const { data: alerts } = useQuery({ queryKey: ['alerts'],       queryFn: () => fetchAlerts({ hours: 24 }) })
  const { data: index  } = useQuery({ queryKey: ['index-stats'],  queryFn: fetchIndexStats })

  return (
    <div className="flex-1 overflow-y-auto p-4 space-y-4 animate-fade-in">

      {/* Page title */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-lg font-semibold text-text-primary">Platform Overview</h1>
          <p className="text-xs text-text-muted mt-0.5">Real-time financial intelligence across all monitored entities</p>
        </div>
        <div className="flex items-center gap-2 text-2xs font-mono text-risk-low">
          <span className="w-1.5 h-1.5 rounded-full bg-risk-low animate-pulse-slow" />
          ALL SYSTEMS OPERATIONAL
        </div>
      </div>

      {/* KPI strip */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        <StatCard icon={Activity}   label="Knowledge Graph Nodes"  value={stats?.totalNodes ?? '—'}          sub={`${stats?.totalRelationships?.toLocaleString() ?? 0} relationships`} />
        <StatCard icon={Database}   label="Indexed Chunks"         value={index?.chunkCount ?? '—'}          sub="Azure AI Search" />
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
              7-Day Activity
            </h2>
            <ResponsiveContainer width="100%" height={160}>
              <AreaChart data={ACTIVITY_DATA} margin={{ top: 0, right: 0, bottom: 0, left: -20 }}>
                <defs>
                  <linearGradient id="alertGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%"  stopColor="#ef4444" stopOpacity={0.3} />
                    <stop offset="95%" stopColor="#ef4444" stopOpacity={0}   />
                  </linearGradient>
                  <linearGradient id="docGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%"  stopColor="#2563eb" stopOpacity={0.3} />
                    <stop offset="95%" stopColor="#2563eb" stopOpacity={0}   />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e3a5f" />
                <XAxis dataKey="t" tick={{ fill: '#475569', fontSize: 11, fontFamily: 'JetBrains Mono' }} axisLine={false} tickLine={false} />
                <YAxis tick={{ fill: '#475569', fontSize: 11, fontFamily: 'JetBrains Mono' }} axisLine={false} tickLine={false} />
                <Tooltip
                  contentStyle={{ background: '#0d1424', border: '1px solid #1e3a5f', borderRadius: 6, fontSize: 12 }}
                  labelStyle={{ color: '#94a3b8' }}
                />
                <Area type="monotone" dataKey="docs"   stroke="#2563eb" strokeWidth={1.5} fill="url(#docGrad)"   name="Documents" />
                <Area type="monotone" dataKey="alerts" stroke="#ef4444" strokeWidth={1.5} fill="url(#alertGrad)" name="Alerts" />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Live alert feed */}
        <div className="panel flex flex-col">
          <div className="flex items-center justify-between px-3 py-3 border-b border-surface-border">
            <h2 className="text-xs font-semibold text-text-secondary uppercase tracking-widest">Live Alerts</h2>
            <Link to="/alerts" className="text-2xs text-brand hover:text-brand-glow transition-colors font-mono">
              View all →
            </Link>
          </div>
          <AlertFeed initialAlerts={alerts ?? []} maxHeight="max-h-[520px]" />
        </div>
      </div>
    </div>
  )
}
