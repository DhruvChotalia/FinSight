import { useQuery } from '@tanstack/react-query'
import { Bell, BellOff } from 'lucide-react'
import { fetchAlerts } from '@/lib/api'
import { AlertFeed } from '@/components/ui/AlertFeed'
import { useAlertStore } from '@/store/alertStore'

export default function Alerts() {
  const { data, isLoading } = useQuery({
    queryKey: ['alerts', 72],
    queryFn: () => fetchAlerts({ hours: 72 }),
    refetchInterval: 30_000,
  })
  const { unreadCount, markAllRead } = useAlertStore()

  return (
    <div className="flex-1 overflow-y-auto p-4 space-y-4 animate-fade-in">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-lg font-semibold text-text-primary">Risk Alerts</h1>
          <p className="text-xs text-text-muted mt-0.5">Last 72 hours · Real-time via SignalR</p>
        </div>
        {unreadCount > 0 && (
          <button onClick={markAllRead} className="btn-ghost text-xs flex items-center gap-1.5">
            <BellOff className="w-3.5 h-3.5" /> Mark all read ({unreadCount})
          </button>
        )}
      </div>

      <div className="panel">
        <div className="flex items-center gap-2 px-4 py-3 border-b border-surface-border">
          <Bell className="w-3.5 h-3.5 text-text-muted" />
          <span className="text-xs text-text-secondary font-medium">
            {data?.length ?? 0} alerts
          </span>
        </div>
        {isLoading ? (
          <div className="flex items-center justify-center py-12">
            <div className="w-5 h-5 border-2 border-brand border-t-transparent rounded-full animate-spin" />
          </div>
        ) : (
          <AlertFeed initialAlerts={data ?? []} maxHeight="max-h-[700px]" />
        )}
      </div>
    </div>
  )
}
