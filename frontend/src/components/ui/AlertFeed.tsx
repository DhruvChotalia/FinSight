import { formatDistanceToNow } from 'date-fns'
import { AlertTriangle, Shield, Newspaper } from 'lucide-react'
import { clsx } from 'clsx'
import { useAlertStore } from '@/store/alertStore'
import type { RiskAlert } from '@/lib/api'

function alertIcon(type: string) {
  if (type === 'HIGH_RISK')     return <AlertTriangle className="w-3.5 h-3.5 text-risk-critical" />
  if (type === 'REGULATORY')    return <Shield className="w-3.5 h-3.5 text-risk-high" />
  return <Newspaper className="w-3.5 h-3.5 text-risk-elevated" />
}

function alertBadge(type: string) {
  if (type === 'HIGH_RISK')     return 'risk-badge-critical'
  if (type === 'ELEVATED_RISK') return 'risk-badge-elevated'
  if (type === 'REGULATORY')    return 'risk-badge-high'
  return 'risk-badge-elevated'
}

function AlertRow({ alert }: { alert: RiskAlert }) {
  return (
    <div className="flex items-start gap-3 px-3 py-2.5 border-b border-surface-border hover:bg-surface-hover transition-colors group animate-slide-in">
      <div className="mt-0.5 flex-shrink-0">{alertIcon(alert.alertType)}</div>
      <div className="flex-1 min-w-0">
        <div className="flex items-center gap-2 mb-0.5">
          <span className="font-mono font-semibold text-xs text-text-primary">{alert.ticker}</span>
          <span className={alertBadge(alert.alertType)}>{alert.alertType.replace('_', ' ')}</span>
          <span className="ml-auto text-2xs text-text-muted tabular-nums flex-shrink-0">
            {formatDistanceToNow(new Date(alert.detectedAt), { addSuffix: true })}
          </span>
        </div>
        <p className="text-xs text-text-secondary truncate leading-relaxed">{alert.summary}</p>
        {alert.riskFactors.length > 0 && (
          <div className="flex flex-wrap gap-1 mt-1.5">
            {alert.riskFactors.slice(0, 3).map((f) => (
              <span key={f} className="text-2xs bg-surface px-1.5 py-0.5 rounded border border-surface-border text-text-muted">
                {f}
              </span>
            ))}
          </div>
        )}
      </div>
      <div className="flex-shrink-0 font-mono text-xs tabular-nums font-semibold">
        <span className={clsx(
          alert.riskScore >= 7.5 ? 'text-risk-critical' :
          alert.riskScore >= 6.0 ? 'text-risk-high' :
          alert.riskScore >= 4.0 ? 'text-risk-elevated' : 'text-risk-low'
        )}>
          {alert.riskScore.toFixed(1)}
        </span>
      </div>
    </div>
  )
}

interface Props {
  initialAlerts?: RiskAlert[]
  maxHeight?: string
  /** Show only each company's newest alert of a type, not the ones it replaced. */
  latestOnly?: boolean
}

export function AlertFeed({ initialAlerts = [], maxHeight = 'max-h-96', latestOnly = false }: Props) {
  const liveAlerts = useAlertStore((s) => s.alerts)
  let allAlerts = [...liveAlerts, ...initialAlerts]
  if (latestOnly) {
    const newest = new Map<string, RiskAlert>()
    for (const a of allAlerts) {
      const key = `${a.ticker}|${a.alertType}`
      const seen = newest.get(key)
      if (!seen || new Date(a.detectedAt) > new Date(seen.detectedAt)) newest.set(key, a)
    }
    allAlerts = [...newest.values()]
  }
  allAlerts = allAlerts.slice(0, 50)

  if (allAlerts.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center py-12 text-text-muted">
        <Shield className="w-8 h-8 mb-3 opacity-30" />
        <p className="text-sm">No alerts in this period</p>
      </div>
    )
  }

  return (
    <div className={clsx('overflow-y-auto', maxHeight)}>
      {allAlerts.map((a) => <AlertRow key={a.id} alert={a} />)}
    </div>
  )
}
