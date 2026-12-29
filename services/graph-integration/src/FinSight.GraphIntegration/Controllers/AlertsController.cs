using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.SignalR;
using FinSight.GraphIntegration.Hubs;
using FinSight.GraphIntegration.Models;
using FinSight.GraphIntegration.Services;

namespace FinSight.GraphIntegration.Controllers;

[ApiController]
[Route("api/[controller]")]
public class AlertsController(
    AlertService alertService,
    GraphService graphService,
    IHubContext<FinSightHub> hubContext,
    ILogger<AlertsController> log) : ControllerBase
{
    /// <summary>Get recent risk alerts, optionally filtered by ticker.</summary>
    [HttpGet]
    public async Task<IActionResult> GetAlerts(
        [FromQuery] string? ticker = null,
        [FromQuery] int hours = 24)
    {
        var alerts = await alertService.GetRecentAlertsAsync(hours, ticker);
        return Ok(alerts);
    }

    [HttpGet("{id:guid}")]
    public async Task<IActionResult> GetAlert(Guid id)
    {
        var alert = await alertService.GetAlertByIdAsync(id);
        return alert is null ? NotFound() : Ok(alert);
    }

    /// <summary>
    /// Manually trigger a risk alert — used by the agent orchestrator when a
    /// high-risk analysis result comes back. Posts to Teams + pushes via SignalR.
    /// </summary>
    [HttpPost]
    public async Task<IActionResult> CreateAlert([FromBody] RiskAlert alert)
    {
        // Push to all connected React dashboard clients
        await hubContext.Clients.All.SendAsync("RiskAlertReceived", alert);

        // Push to ticker-specific subscribers
        await hubContext.Clients
            .Group($"ticker-{alert.Ticker}")
            .SendAsync("RiskAlertReceived", alert);

        AlertMetrics.Generated.Add(1);

        // Post to Teams if critical
        if (alert.RiskScore >= 7.0 && graphService.IsConfigured)
        {
            await graphService.PostTeamsAlertAsync(alert);
            alert.TeamsNotified = true;
        }

        // Publish to Service Bus for async agent deep-dive
        await alertService.PublishToServiceBusAsync(alert);

        log.LogInformation("Alert created: {Ticker} | {AlertType} | score={Score}",
            alert.Ticker, alert.AlertType, alert.RiskScore);

        return CreatedAtAction(nameof(GetAlert), new { id = alert.Id }, alert);
    }

    /// <summary>Receive a completed agent analysis result and persist + notify.</summary>
    [HttpPost("analysis")]
    public async Task<IActionResult> ReceiveAnalysis([FromBody] AgentAnalysisResult result)
    {
        var saved = await alertService.SaveAnalysisResultAsync(result);

        await hubContext.Clients.All.SendAsync("AgentAnalysisComplete", saved);

        if (result.Ticker is not null && graphService.IsConfigured)
        {
            await graphService.PostAnalysisResultAsync(result);
        }

        return CreatedAtAction(nameof(GetAlerts), new { }, saved);
    }

    /// <summary>Get recent agent analysis results.</summary>
    [HttpGet("analyses")]
    public async Task<IActionResult> GetAnalyses(
        [FromQuery] string? ticker = null,
        [FromQuery] int limit = 20)
    {
        var results = await alertService.GetRecentAnalysesAsync(ticker, limit);
        return Ok(results);
    }
}
