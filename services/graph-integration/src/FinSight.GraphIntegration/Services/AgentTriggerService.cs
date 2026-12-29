using System.Net.Http.Json;
using System.Text.Json;
using FinSight.GraphIntegration.Data;
using FinSight.GraphIntegration.Hubs;
using FinSight.GraphIntegration.Models;
using Microsoft.AspNetCore.SignalR;
using Microsoft.EntityFrameworkCore;

namespace FinSight.GraphIntegration.Services;

/// <summary>
/// Background IHostedService that:
/// 1. Polls the agent orchestrator every N minutes for high-risk companies
/// 2. Saves alerts to PostgreSQL via EF Core
/// 3. Posts Teams notifications for critical alerts (score >= 7.0)
/// 4. Pushes real-time events to the React dashboard via SignalR
/// 5. Publishes to Azure Service Bus for async downstream processing
/// </summary>
public class AgentTriggerService(
    IServiceScopeFactory scopeFactory,
    IHttpClientFactory httpFactory,
    IHubContext<FinSightHub> hubContext,
    IConfiguration config,
    ILogger<AgentTriggerService> log) : BackgroundService
{
    private static readonly string[] WatchedTickers =
        ["AAPL", "MSFT", "TSLA", "JPM", "GS", "AMZN", "NVDA"];

    private readonly TimeSpan _interval = TimeSpan.FromMinutes(
        int.TryParse(config["AgentTrigger:IntervalMinutes"], out var m) ? m : 15);

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        log.LogInformation("AgentTriggerService started — interval: {Interval}", _interval);

        // Initial delay to let all services come up
        await Task.Delay(TimeSpan.FromSeconds(30), stoppingToken);

        while (!stoppingToken.IsCancellationRequested)
        {
            try
            {
                await RunScanCycleAsync(stoppingToken);
            }
            catch (Exception ex)
            {
                log.LogError(ex, "AgentTriggerService scan cycle failed");
            }

            await Task.Delay(_interval, stoppingToken);
        }
    }

    private async Task RunScanCycleAsync(CancellationToken ct)
    {
        log.LogInformation("Starting risk scan for {Count} tickers", WatchedTickers.Length);
        using var scope = scopeFactory.CreateScope();
        var db = scope.ServiceProvider.GetRequiredService<FinSightDbContext>();
        AlertService alertService;
        try
        {
            alertService = scope.ServiceProvider.GetRequiredService<AlertService>();
        }
        catch (Exception ex)
        {
            log.LogWarning("AlertService unavailable (missing config?): {Msg}", ex.Message);
            return;
        }
        GraphService? graphService = null;
        try { graphService = scope.ServiceProvider.GetRequiredService<GraphService>(); }
        catch (Exception ex) { log.LogWarning("GraphService unavailable (missing config?): {Msg}", ex.Message); }

        foreach (var ticker in WatchedTickers)
        {
            if (ct.IsCancellationRequested) break;
            await ProcessTickerAsync(ticker, db, graphService, alertService, ct);
        }
    }

    private async Task ProcessTickerAsync(
        string ticker,
        FinSightDbContext db,
        GraphService? graphService,
        AlertService alertService,
        CancellationToken ct)
    {
        var graphUrl = config["Services:GraphServiceUrl"] ?? "http://knowledge-graph:8002";
        using var http = httpFactory.CreateClient();

        var response = await http.GetAsync($"{graphUrl}/company/{ticker}/risk-profile", ct);
        if (!response.IsSuccessStatusCode)
        {
            log.LogDebug("No risk profile for {Ticker} — skipping", ticker);
            return;
        }

        var profile = await response.Content.ReadFromJsonAsync<JsonElement>(cancellationToken: ct);
        var riskScore = profile.GetProperty("riskScore").GetDouble();
        var companyName = profile.GetProperty("companyName").GetString() ?? ticker;

        var riskFactors = profile.GetProperty("riskFactors")
            .EnumerateArray()
            .Select(e => e.GetString() ?? "")
            .Where(s => !string.IsNullOrEmpty(s))
            .ToList();

        // Only fire alert if risk score is elevated and not already alerted in last hour
        if (riskScore < 5.0) return;

        var recentAlert = await db.RiskAlerts
            .Where(a => a.Ticker == ticker && a.DetectedAt > DateTime.UtcNow.AddHours(-1))
            .AnyAsync(ct);
        if (recentAlert) return;

        var alertType = riskScore >= 7.0 ? "HIGH_RISK" : "ELEVATED_RISK";
        var alert = new RiskAlert
        {
            Ticker = ticker,
            CompanyName = companyName,
            AlertType = alertType,
            Summary = $"{companyName} has a risk score of {riskScore:F1}/10 with {riskFactors.Count} active risk factors.",
            RiskScore = riskScore,
            RiskFactors = riskFactors,
        };

        // Persist to PostgreSQL
        db.RiskAlerts.Add(alert);
        await db.SaveChangesAsync(ct);
        AlertMetrics.Generated.Add(1);

        // Push real-time to React dashboard via SignalR
        await hubContext.Clients.All.SendAsync("RiskAlertReceived", alert, ct);
        log.LogInformation("SignalR push: RiskAlertReceived for {Ticker} score={Score}", ticker, riskScore);

        // Post to Teams for critical alerts, when Microsoft Graph is configured
        if (riskScore >= 7.0 && graphService is { IsConfigured: true })
        {
            await graphService.PostTeamsAlertAsync(alert, ct);
            alert.TeamsNotified = true;
            await db.SaveChangesAsync(ct);
        }

        // Publish to Azure Service Bus for async agent deep-dive
        await alertService.PublishToServiceBusAsync(alert, ct);
    }
}
