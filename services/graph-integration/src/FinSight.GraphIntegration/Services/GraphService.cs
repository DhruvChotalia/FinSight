using Microsoft.Graph;
using Microsoft.Graph.Models;
using Azure.Identity;
using FinSight.GraphIntegration.Models;

namespace FinSight.GraphIntegration.Services;

/// <summary>
/// Wraps the Microsoft Graph SDK 5.x.
/// Uses ClientSecretCredential (service principal / client credentials flow)
/// to access Teams channels, Calendar, and OneDrive on behalf of the app.
/// </summary>
public class GraphService
{
    private const string NotConfigured = "not-configured";

    private readonly GraphServiceClient _graphClient;
    private readonly ILogger<GraphService> _log;
    private readonly string _teamsTeamId;
    private readonly string _teamsChannelId;

    /// <summary>False until Microsoft 365 credentials are supplied; callers skip Teams posts.</summary>
    public bool IsConfigured { get; }

    public GraphService(IConfiguration config, ILogger<GraphService> log)
    {
        _log = log;
        // appsettings.json ships these as empty strings, which the credential rejects.
        string Setting(string key) =>
            config[$"MicrosoftGraph:{key}"] is { Length: > 0 } value ? value : NotConfigured;

        _teamsTeamId = Setting("TeamsTeamId");
        _teamsChannelId = Setting("TeamsChannelId");

        var tenantId = Setting("TenantId");
        var clientId = Setting("ClientId");
        var clientSecret = Setting("ClientSecret");
        IsConfigured = !new[] { tenantId, clientId, clientSecret, _teamsTeamId, _teamsChannelId }
            .Contains(NotConfigured);

        var credential = new ClientSecretCredential(
            tenantId:     tenantId,
            clientId:     clientId,
            clientSecret: clientSecret
        );

        _graphClient = new GraphServiceClient(credential, [
            "https://graph.microsoft.com/.default"
        ]);
    }

    // ── Teams ─────────────────────────────────────────────────────────────────

    /// <summary>Post a risk alert to the configured Teams channel as an adaptive card message.</summary>
    public async Task PostTeamsAlertAsync(RiskAlert alert, CancellationToken ct = default)
    {
        var body = new ChatMessage
        {
            Subject = $"[FinSight Alert] {alert.AlertType}: {alert.Ticker}",
            Body = new ItemBody
            {
                ContentType = BodyType.Html,
                Content = BuildTeamsAlertHtml(alert),
            },
            Importance = alert.RiskScore >= 7.0 ? ChatMessageImportance.Urgent : ChatMessageImportance.Normal,
        };

        await _graphClient.Teams[_teamsTeamId]
            .Channels[_teamsChannelId]
            .Messages
            .PostAsync(body, cancellationToken: ct);

        AlertMetrics.TeamsSent.Add(1);
        _log.LogInformation("Teams alert posted: {Ticker} | {AlertType} | score={Score}",
            alert.Ticker, alert.AlertType, alert.RiskScore);
    }

    /// <summary>Post an agent analysis result summary to Teams.</summary>
    public async Task PostAnalysisResultAsync(AgentAnalysisResult result, CancellationToken ct = default)
    {
        var body = new ChatMessage
        {
            Subject = $"[FinSight Analysis] {result.Ticker ?? "Market"} — {result.AgentUsed}",
            Body = new ItemBody
            {
                ContentType = BodyType.Html,
                Content = $"<b>Query:</b> {result.Query}<br><br>"
                        + $"<b>Answer:</b> {result.Answer}<br><br>"
                        + $"<i>Tools used: {string.Join(", ", result.ToolsInvoked)} | "
                        + $"Chunks: {result.ContextChunksUsed}</i>",
            },
        };

        await _graphClient.Teams[_teamsTeamId]
            .Channels[_teamsChannelId]
            .Messages
            .PostAsync(body, cancellationToken: ct);
    }

    // ── Calendar ──────────────────────────────────────────────────────────────

    /// <summary>
    /// Look up upcoming earnings-related events from the user's Microsoft 365 calendar.
    /// Uses the app's delegated permissions to read calendar events containing
    /// ticker symbols or "earnings" in the subject.
    /// </summary>
    public async Task<List<EarningsEvent>> GetUpcomingEarningsEventsAsync(
        string userPrincipalName,
        int daysAhead = 30,
        CancellationToken ct = default)
    {
        var now = DateTime.UtcNow;
        var end = now.AddDays(daysAhead);

        var events = await _graphClient.Users[userPrincipalName]
            .CalendarView
            .GetAsync(config =>
            {
                config.QueryParameters.StartDateTime = now.ToString("o");
                config.QueryParameters.EndDateTime = end.ToString("o");
                config.QueryParameters.Filter = "contains(subject,'earnings') or contains(subject,'Q1') or contains(subject,'Q2') or contains(subject,'Q3') or contains(subject,'Q4')";
                config.QueryParameters.Select = ["subject", "start", "end", "id"];
                config.QueryParameters.Top = 50;
            }, ct);

        var results = new List<EarningsEvent>();
        foreach (var ev in events?.Value ?? [])
        {
            if (ev.Subject is null || ev.Start?.DateTime is null) continue;
            results.Add(new EarningsEvent
            {
                Ticker = ExtractTickerFromSubject(ev.Subject),
                CompanyName = ev.Subject,
                EventDate = DateTime.Parse(ev.Start.DateTime),
                EventType = "EARNINGS_CALL",
                CalendarEventId = ev.Id,
            });
        }

        _log.LogInformation("Found {Count} earnings events in calendar for {User}", results.Count, userPrincipalName);
        return results;
    }

    // ── OneDrive / SharePoint ─────────────────────────────────────────────────

    /// <summary>Upload an analysis report to the FinSight SharePoint drive.</summary>
    public async Task UploadReportAsync(
        string siteId,
        string fileName,
        Stream content,
        CancellationToken ct = default)
    {
        // Graph SDK v5: upload via /drives/{drive-id}/root:/{path}:/content
        var drive = await _graphClient.Sites[siteId].Drive.GetAsync(cancellationToken: ct);
        if (drive?.Id == null) return;
        await _graphClient.Drives[drive.Id]
            .Root
            .ItemWithPath($"FinSight/Reports/{fileName}")
            .Content
            .PutAsync(content, cancellationToken: ct);

        _log.LogInformation("Uploaded report {FileName} to SharePoint site {SiteId}", fileName, siteId);
    }

    // ── Helpers ───────────────────────────────────────────────────────────────

    private static string BuildTeamsAlertHtml(RiskAlert alert)
    {
        var factors = alert.RiskFactors.Count > 0
            ? $"<br><b>Risk Factors:</b> {string.Join(", ", alert.RiskFactors)}"
            : "";
        return $"<b>Company:</b> {alert.CompanyName} ({alert.Ticker})<br>"
             + $"<b>Risk Score:</b> {alert.RiskScore:F1}/10<br>"
             + $"<b>Summary:</b> {alert.Summary}"
             + factors;
    }

    private static string ExtractTickerFromSubject(string subject)
    {
        // Simple heuristic: look for 1-5 uppercase letters in brackets e.g. [AAPL]
        var match = System.Text.RegularExpressions.Regex.Match(subject, @"\[([A-Z]{1,5})\]");
        return match.Success ? match.Groups[1].Value : "UNKNOWN";
    }
}
