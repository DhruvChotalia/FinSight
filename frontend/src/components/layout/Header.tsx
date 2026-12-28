import { useNavigate } from 'react-router-dom'
import { Search, Wifi, WifiOff } from 'lucide-react'
import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { fetchGraphStats } from '@/lib/api'
import { format } from 'date-fns'

export function Header() {
  const navigate = useNavigate()
  const [search, setSearch] = useState('')
  const { data: stats } = useQuery({ queryKey: ['graph-stats'], queryFn: fetchGraphStats, refetchInterval: 60_000 })
  const now = new Date()

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault()
    if (search.trim()) {
      navigate(`/search?q=${encodeURIComponent(search.trim())}`)
      setSearch('')
    }
  }

  return (
    <header className="h-14 flex items-center justify-between px-4 border-b border-surface-border bg-surface flex-shrink-0">
      {/* Search */}
      <form onSubmit={handleSearch} className="flex-1 max-w-md">
        <div className="relative">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-3.5 h-3.5 text-text-muted" />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search companies, risk factors, filings…"
            className="w-full bg-surface-elevated border border-surface-border rounded-md pl-9 pr-4 py-1.5
                       text-sm text-text-primary placeholder:text-text-muted
                       focus:outline-none focus:border-brand focus:ring-1 focus:ring-brand
                       transition-colors"
          />
        </div>
      </form>

      {/* Right cluster */}
      <div className="flex items-center gap-6 ml-6">
        {/* Live graph stats */}
        {stats && (
          <div className="hidden xl:flex items-center gap-5 text-2xs font-mono text-text-muted">
            <Stat label="NODES"  value={stats.totalNodes.toLocaleString()} />
            <Stat label="EDGES"  value={stats.totalRelationships.toLocaleString()} />
            <Stat label="COS"    value={stats.companyCount.toLocaleString()} />
            <Stat label="DOCS"   value={stats.documentCount.toLocaleString()} />
          </div>
        )}

        {/* Connection indicator */}
        <div className="flex items-center gap-1.5 text-2xs text-risk-low">
          <Wifi className="w-3 h-3" />
          <span className="hidden sm:block font-mono">LIVE</span>
        </div>

        {/* Clock */}
        <span className="hidden md:block text-2xs font-mono text-text-muted tabular-nums">
          {format(now, 'HH:mm:ss')} UTC
        </span>
      </div>
    </header>
  )
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex flex-col items-center gap-0.5">
      <span className="tracking-widest text-text-muted">{label}</span>
      <span className="text-text-secondary font-semibold">{value}</span>
    </div>
  )
}
