import { NavLink } from 'react-router-dom'
import {
  LayoutDashboard, Search, MessageSquare, Bell,
  Building2, Activity, Settings, Zap,
} from 'lucide-react'
import { useAlertStore } from '@/store/alertStore'
import { clsx } from 'clsx'

const NAV = [
  { to: '/',          icon: LayoutDashboard, label: 'Overview'  },
  { to: '/search',    icon: Search,          label: 'Search'    },
  { to: '/ask',       icon: MessageSquare,   label: 'Ask AI'    },
  { to: '/alerts',    icon: Bell,            label: 'Alerts'    },
  { to: '/companies', icon: Building2,       label: 'Companies' },
  { to: '/graph',     icon: Activity,        label: 'Graph'     },
]

export function Sidebar() {
  const unread = useAlertStore((s) => s.unreadCount)

  return (
    <aside className="w-16 lg:w-56 flex-shrink-0 bg-surface border-r border-surface-border flex flex-col h-full">
      {/* Logo */}
      <div className="h-14 flex items-center px-4 border-b border-surface-border">
        <div className="flex items-center gap-2.5">
          <div className="w-7 h-7 rounded bg-brand flex items-center justify-center shadow-glow-blue">
            <Zap className="w-4 h-4 text-white" />
          </div>
          <span className="hidden lg:block font-semibold text-sm tracking-wide text-text-primary">
            FinSight
          </span>
        </div>
      </div>

      {/* Nav */}
      <nav className="flex-1 py-3 px-2 space-y-0.5 overflow-y-auto">
        {NAV.map(({ to, icon: Icon, label }) => (
          <NavLink
            key={to}
            to={to}
            end={to === '/'}
            className={({ isActive }) =>
              clsx(
                'flex items-center gap-3 px-2.5 py-2 rounded-md text-sm transition-colors duration-150',
                isActive
                  ? 'bg-brand/15 text-brand-glow font-medium'
                  : 'text-text-secondary hover:bg-surface-hover hover:text-text-primary'
              )
            }
          >
            <div className="relative flex-shrink-0">
              <Icon className="w-4 h-4" />
              {label === 'Alerts' && unread > 0 && (
                <span className="absolute -top-1 -right-1 w-3.5 h-3.5 bg-risk-critical rounded-full flex items-center justify-center text-white text-2xs font-bold">
                  {unread > 9 ? '9+' : unread}
                </span>
              )}
            </div>
            <span className="hidden lg:block">{label}</span>
          </NavLink>
        ))}
      </nav>

      {/* Bottom */}
      <div className="p-2 border-t border-surface-border">
        <NavLink
          to="/settings"
          className="flex items-center gap-3 px-2.5 py-2 rounded-md text-sm text-text-muted hover:text-text-secondary hover:bg-surface-hover transition-colors"
        >
          <Settings className="w-4 h-4 flex-shrink-0" />
          <span className="hidden lg:block">Settings</span>
        </NavLink>
      </div>
    </aside>
  )
}
