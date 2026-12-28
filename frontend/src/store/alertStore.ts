import { create } from 'zustand'
import type { RiskAlert } from '@/lib/api'

interface AlertStore {
  alerts: RiskAlert[]
  unreadCount: number
  addAlert: (alert: RiskAlert) => void
  markAllRead: () => void
  clearAlerts: () => void
}

export const useAlertStore = create<AlertStore>((set) => ({
  alerts: [],
  unreadCount: 0,
  addAlert: (alert) =>
    set((state) => ({
      alerts: [alert, ...state.alerts].slice(0, 100), // cap at 100
      unreadCount: state.unreadCount + 1,
    })),
  markAllRead: () => set({ unreadCount: 0 }),
  clearAlerts: () => set({ alerts: [], unreadCount: 0 }),
}))
