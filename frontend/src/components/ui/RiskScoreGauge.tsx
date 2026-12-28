import { clsx } from 'clsx'

interface Props { score: number; size?: 'sm' | 'md' | 'lg' }

function riskColor(score: number) {
  if (score >= 7.5) return { stroke: '#ef4444', text: 'text-risk-critical', label: 'CRITICAL' }
  if (score >= 6.0) return { stroke: '#f97316', text: 'text-risk-high',     label: 'HIGH'     }
  if (score >= 4.0) return { stroke: '#f59e0b', text: 'text-risk-elevated', label: 'ELEVATED' }
  return               { stroke: '#10b981', text: 'text-risk-low',      label: 'LOW'      }
}

export function RiskScoreGauge({ score, size = 'md' }: Props) {
  const dim = size === 'sm' ? 56 : size === 'lg' ? 96 : 72
  const r = (dim / 2) - 6
  const circumference = 2 * Math.PI * r
  // Gauge is 240° arc (from 150° to 390°), so offset = circumference - arc_portion
  const arcFraction = (score / 10) * (240 / 360)
  const dashOffset = circumference * (1 - arcFraction)
  const { stroke, text, label } = riskColor(score)

  return (
    <div className="flex flex-col items-center gap-1">
      <div className="relative" style={{ width: dim, height: dim }}>
        <svg width={dim} height={dim} className="-rotate-[150deg]">
          {/* Track */}
          <circle
            cx={dim / 2} cy={dim / 2} r={r}
            fill="none" stroke="#1e3a5f" strokeWidth={size === 'sm' ? 4 : 5}
            strokeDasharray={circumference}
            strokeDashoffset={circumference * (1 - 240 / 360)}
            strokeLinecap="round"
          />
          {/* Value arc */}
          <circle
            cx={dim / 2} cy={dim / 2} r={r}
            fill="none" stroke={stroke} strokeWidth={size === 'sm' ? 4 : 5}
            strokeDasharray={circumference}
            strokeDashoffset={dashOffset + circumference * (1 - 240 / 360)}
            strokeLinecap="round"
            style={{ transition: 'stroke-dashoffset 0.6s ease-out' }}
          />
        </svg>
        {/* Score text */}
        <div className="absolute inset-0 flex flex-col items-center justify-center rotate-0">
          <span className={clsx('font-mono font-bold tabular-nums', text, size === 'sm' ? 'text-sm' : 'text-xl')}>
            {score.toFixed(1)}
          </span>
          {size !== 'sm' && (
            <span className="text-2xs text-text-muted font-mono tracking-wide">/10</span>
          )}
        </div>
      </div>
      {size !== 'sm' && (
        <span className={clsx('text-2xs font-mono font-semibold tracking-widest', text)}>{label}</span>
      )}
    </div>
  )
}
