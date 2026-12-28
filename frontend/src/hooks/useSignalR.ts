import { useEffect, useRef } from 'react'
import * as signalR from '@microsoft/signalr'
import { useAlertStore } from '@/store/alertStore'
import type { RiskAlert } from '@/lib/api'

const HUB_URL = '/hubs/finsight'

export function useSignalR() {
  const connectionRef = useRef<signalR.HubConnection | null>(null)
  const addAlert = useAlertStore((s) => s.addAlert)

  useEffect(() => {
    const connection = new signalR.HubConnectionBuilder()
      .withUrl(HUB_URL)
      .withAutomaticReconnect([0, 2000, 5000, 10000, 30000])
      .configureLogging(signalR.LogLevel.Warning)
      .build()

    // Real-time risk alert pushed by AgentTriggerService
    connection.on('RiskAlertReceived', (alert: RiskAlert) => {
      addAlert(alert)
    })

    // Agent finished a full analysis cycle
    connection.on('AgentAnalysisComplete', (result: unknown) => {
      console.info('[SignalR] AgentAnalysisComplete', result)
    })

    // Earnings event found in Microsoft 365 calendar
    connection.on('EarningsEventDetected', (event: unknown) => {
      console.info('[SignalR] EarningsEventDetected', event)
    })

    connection
      .start()
      .then(() => console.info('[SignalR] Connected to FinSight hub'))
      .catch((err) => console.error('[SignalR] Connection failed', err))

    connectionRef.current = connection

    return () => {
      connection.stop()
    }
  }, [addAlert])

  const subscribeTicker = (ticker: string) => {
    connectionRef.current?.invoke('SubscribeTicker', ticker)
  }

  const unsubscribeTicker = (ticker: string) => {
    connectionRef.current?.invoke('UnsubscribeTicker', ticker)
  }

  return { subscribeTicker, unsubscribeTicker }
}
