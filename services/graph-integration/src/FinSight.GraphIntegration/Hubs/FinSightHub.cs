using Microsoft.AspNetCore.SignalR;
using FinSight.GraphIntegration.Models;

namespace FinSight.GraphIntegration.Hubs;

/// <summary>
/// SignalR hub for real-time push to the React dashboard (Layer 8).
///
/// Events pushed from server to clients:
///   RiskAlertReceived(RiskAlert)       — new elevated/high risk alert detected
///   EarningsEventDetected(EarningsEvent) — upcoming earnings call found in calendar
///   AgentAnalysisComplete(AgentAnalysisResult) — agent finished analysis
///   GraphStatsUpdated(object)          — knowledge graph node/edge counts refreshed
///
/// Methods clients can call:
///   SubscribeTicker(string ticker)     — join ticker-specific group
///   UnsubscribeTicker(string ticker)   — leave ticker group
/// </summary>
public class FinSightHub(ILogger<FinSightHub> log) : Hub
{
    public async Task SubscribeTicker(string ticker)
    {
        await Groups.AddToGroupAsync(Context.ConnectionId, $"ticker-{ticker.ToUpper()}");
        log.LogDebug("Client {ConnectionId} subscribed to ticker {Ticker}", Context.ConnectionId, ticker);
    }

    public async Task UnsubscribeTicker(string ticker)
    {
        await Groups.RemoveFromGroupAsync(Context.ConnectionId, $"ticker-{ticker.ToUpper()}");
        log.LogDebug("Client {ConnectionId} unsubscribed from ticker {Ticker}", Context.ConnectionId, ticker);
    }

    public override async Task OnConnectedAsync()
    {
        log.LogInformation("Client connected: {ConnectionId}", Context.ConnectionId);
        await base.OnConnectedAsync();
    }

    public override async Task OnDisconnectedAsync(Exception? exception)
    {
        log.LogInformation("Client disconnected: {ConnectionId}", Context.ConnectionId);
        await base.OnDisconnectedAsync(exception);
    }
}
