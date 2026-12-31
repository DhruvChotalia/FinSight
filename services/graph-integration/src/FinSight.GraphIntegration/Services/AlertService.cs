using System.Text.Json;
using Azure.Messaging.ServiceBus;
using FinSight.GraphIntegration.Data;
using FinSight.GraphIntegration.Models;
using Microsoft.EntityFrameworkCore;

namespace FinSight.GraphIntegration.Services;

/// <summary>
/// Manages risk alerts: retrieval, persistence, and Azure Service Bus publishing.
/// Service Bus enables async agent deep-dive analysis — the agent orchestrator
/// consumes these messages and runs a full risk_analyst pipeline per alert.
/// </summary>
public class AlertService(
    FinSightDbContext db,
    IConfiguration config,
    ILogger<AlertService> log)
{
    private ServiceBusSender? _sender;

    private ServiceBusSender GetSender()
    {
        if (_sender is null)
        {
            var connectionString = config["AzureServiceBus:ConnectionString"]
                ?? throw new InvalidOperationException("AzureServiceBus:ConnectionString not configured");
            var queueName = config["AzureServiceBus:AlertQueueName"] ?? "finsight-risk-alerts";
            var client = new ServiceBusClient(connectionString);
            _sender = client.CreateSender(queueName);
        }
        return _sender;
    }

    public async Task<List<RiskAlert>> GetRecentAlertsAsync(int hours = 24, string? ticker = null)
    {
        var query = db.RiskAlerts
            .Where(a => a.DetectedAt > DateTime.UtcNow.AddHours(-hours))
            .OrderByDescending(a => a.RiskScore);

        if (ticker is not null)
            query = (IOrderedQueryable<RiskAlert>)query.Where(a => a.Ticker == ticker);

        return await query.Take(50).ToListAsync();
    }

    public async Task<RiskAlert?> GetAlertByIdAsync(Guid id) =>
        await db.RiskAlerts.FindAsync(id);

    /// <summary>
    /// True when the ticker's most recent alert already reported the same type, score and
    /// risk factors. The order of the risk factors is ignored: the graph doesn't fix one.
    /// </summary>
    public async Task<bool> IsRepeatAsync(RiskAlert alert, CancellationToken ct = default)
    {
        var last = await db.RiskAlerts
            .Where(a => a.Ticker == alert.Ticker)
            .OrderByDescending(a => a.DetectedAt)
            .FirstOrDefaultAsync(ct);

        return last is not null
            && last.AlertType == alert.AlertType
            && last.RiskScore == alert.RiskScore
            && last.RiskFactors.ToHashSet().SetEquals(alert.RiskFactors);
    }

    public async Task SaveAlertAsync(RiskAlert alert, CancellationToken ct = default)
    {
        db.RiskAlerts.Add(alert);
        await db.SaveChangesAsync(ct);
    }

    /// <summary>
    /// Post recent high-risk alerts that Teams hasn't accepted yet, oldest first. An alert that
    /// failed stays unsent, so the next scan tries it again for up to a day.
    /// </summary>
    public async Task<int> SendPendingTeamsAlertsAsync(TeamsNotifier teams, CancellationToken ct = default)
    {
        if (!teams.IsConfigured) return 0;
        var since = DateTime.UtcNow.AddDays(-1);
        var pending = await db.RiskAlerts
            .Where(a => !a.TeamsNotified && a.RiskScore >= TeamsNotifier.AlertThreshold && a.DetectedAt > since)
            .OrderBy(a => a.DetectedAt)
            .ToListAsync(ct);

        var sent = 0;
        foreach (var alert in pending)
        {
            if (!await teams.PostAlertAsync(alert, ct)) break;   // Teams is down: don't wait for every alert to fail
            alert.TeamsNotified = true;
            await db.SaveChangesAsync(ct);
            sent++;
        }
        return sent;
    }

    public async Task PublishToServiceBusAsync(RiskAlert alert, CancellationToken ct = default)
    {
        try
        {
            var payload = JsonSerializer.Serialize(new
            {
                alertId = alert.Id,
                ticker = alert.Ticker,
                riskScore = alert.RiskScore,
                alertType = alert.AlertType,
                detectedAt = alert.DetectedAt,
            });

            var message = new ServiceBusMessage(payload)
            {
                Subject = $"risk-alert/{alert.AlertType}/{alert.Ticker}",
                ContentType = "application/json",
                MessageId = alert.Id.ToString(),
            };

            await GetSender().SendMessageAsync(message, ct);
            log.LogInformation("Published alert {AlertId} for {Ticker} to Service Bus", alert.Id, alert.Ticker);
        }
        catch (Exception ex)
        {
            // Non-fatal: SignalR + Teams notifications already sent
            log.LogWarning(ex, "Service Bus publish failed for alert {AlertId}", alert.Id);
        }
    }

    public async Task<AgentAnalysisResult> SaveAnalysisResultAsync(AgentAnalysisResult result)
    {
        db.AgentAnalysisResults.Add(result);
        await db.SaveChangesAsync();
        return result;
    }

    public async Task<List<AgentAnalysisResult>> GetRecentAnalysesAsync(string? ticker = null, int limit = 20)
    {
        var query = db.AgentAnalysisResults
            .OrderByDescending(r => r.CompletedAt)
            .AsQueryable();

        if (ticker is not null)
            query = query.Where(r => r.Ticker == ticker);

        return await query.Take(limit).ToListAsync();
    }
}
