import { useState, useEffect } from 'react'
import { useSearchParams, Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { Search as SearchIcon, ExternalLink, Filter, Loader2 } from 'lucide-react'
import { searchDocuments } from '@/lib/api'
import { clsx } from 'clsx'
import { formatDistanceToNow } from 'date-fns'

const MODES = ['hybrid', 'vector', 'keyword'] as const
type Mode = typeof MODES[number]

function ScoreBadge({ score }: { score: number }) {
  return (
    <span className="font-mono text-2xs text-text-muted tabular-nums">
      {(score * 100).toFixed(0)}%
    </span>
  )
}

export default function SearchPage() {
  const [params, setParams] = useSearchParams()
  const [query, setQuery] = useState(params.get('q') ?? '')
  const [mode, setMode] = useState<Mode>('hybrid')
  const [ticker, setTicker] = useState('')

  useEffect(() => {
    const q = params.get('q')
    if (q) setQuery(q)
  }, [params])

  const { data, isFetching } = useQuery({
    queryKey: ['search', query, mode, ticker],
    queryFn: () => searchDocuments({ q: query, mode, ticker: ticker || undefined, top: 10 }),
    enabled: query.length >= 2,
  })

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault()
    if (query.trim()) setParams({ q: query.trim() })
  }

  return (
    <div className="flex-1 overflow-y-auto p-4 space-y-4 animate-fade-in">

      {/* Search bar */}
      <form onSubmit={handleSearch} className="flex gap-2">
        <div className="relative flex-1">
          <SearchIcon className="absolute left-3.5 top-1/2 -translate-y-1/2 w-4 h-4 text-text-muted" />
          <input
            value={query}
            onChange={e => setQuery(e.target.value)}
            placeholder="Search SEC filings, news, risk factors, companies…"
            className="w-full bg-surface-elevated border border-surface-border rounded-lg pl-10 pr-4 py-2.5
                       text-sm text-text-primary placeholder:text-text-muted
                       focus:outline-none focus:border-brand focus:ring-1 focus:ring-brand transition-colors"
          />
        </div>
        <button type="submit" className="btn-primary">Search</button>
      </form>

      {/* Filters */}
      <div className="flex flex-wrap items-center gap-3">
        <div className="flex items-center gap-1 text-2xs text-text-muted">
          <Filter className="w-3 h-3" /> Mode:
        </div>
        {MODES.map(m => (
          <button
            key={m}
            onClick={() => setMode(m)}
            className={clsx(
              'text-xs font-mono px-3 py-1.5 rounded border transition-colors',
              mode === m
                ? 'bg-brand/15 border-brand/50 text-brand-glow'
                : 'border-surface-border text-text-muted hover:border-brand/30 hover:text-text-secondary'
            )}
          >
            {m}
          </button>
        ))}
        <div className="ml-auto">
          <input
            value={ticker}
            onChange={e => setTicker(e.target.value.toUpperCase())}
            placeholder="Filter: AAPL"
            className="bg-surface-elevated border border-surface-border rounded px-3 py-1.5
                       text-xs font-mono text-text-primary placeholder:text-text-muted w-32
                       focus:outline-none focus:border-brand transition-colors"
          />
        </div>
      </div>

      {/* Results */}
      {isFetching && (
        <div className="flex items-center justify-center py-12">
          <Loader2 className="w-5 h-5 text-brand animate-spin" />
        </div>
      )}

      {data && !isFetching && (
        <div className="space-y-2">
          <div className="flex items-center justify-between">
            <p className="text-xs text-text-muted">
              {data.totalCount} results · <span className="font-mono">{data.searchMode}</span>
            </p>
          </div>

          {data.results.map((r, i) => (
            <div key={r.chunkId}
              className="panel p-4 hover:border-brand/30 transition-all">
              <div className="flex items-start justify-between gap-4 mb-2">
                <div className="flex items-center gap-2 flex-wrap">
                  <span className="text-xs font-mono font-semibold text-text-muted">#{i + 1}</span>
                  {r.ticker && (
                    <Link to={`/company/${r.ticker}`}
                      className="font-mono font-bold text-xs text-brand hover:text-brand-glow transition-colors">
                      {r.ticker}
                    </Link>
                  )}
                  <span className="text-2xs font-mono bg-surface-elevated px-2 py-0.5 rounded border border-surface-border text-text-muted uppercase">
                    {r.sourceType}
                  </span>
                  {r.publishedAt && (
                    <span className="text-2xs text-text-muted">
                      {formatDistanceToNow(new Date(r.publishedAt), { addSuffix: true })}
                    </span>
                  )}
                </div>
                <div className="flex items-center gap-2 flex-shrink-0">
                  <ScoreBadge score={r.score} />
                  {r.url && (
                    <a href={r.url} target="_blank" rel="noopener noreferrer">
                      <ExternalLink className="w-3 h-3 text-text-muted hover:text-brand transition-colors" />
                    </a>
                  )}
                </div>
              </div>
              <p className="text-sm text-text-secondary leading-relaxed">{r.content}</p>
              {r.entities.length > 0 && (
                <div className="flex flex-wrap gap-1 mt-2">
                  {r.entities.slice(0, 5).map(e => (
                    <span key={e} className="text-2xs bg-brand/10 text-brand-glow px-2 py-0.5 rounded border border-brand/20">
                      {e}
                    </span>
                  ))}
                </div>
              )}
            </div>
          ))}

          {data.results.length === 0 && (
            <div className="flex flex-col items-center py-16 text-text-muted">
              <SearchIcon className="w-8 h-8 mb-3 opacity-30" />
              <p className="text-sm">No results found for "{query}"</p>
              <p className="text-xs mt-1">Try a different search mode or broader terms</p>
            </div>
          )}
        </div>
      )}
    </div>
  )
}
