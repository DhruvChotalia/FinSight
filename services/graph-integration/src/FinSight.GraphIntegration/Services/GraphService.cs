using Microsoft.Graph;
using Azure.Identity;
using FinSight.GraphIntegration.Models;

namespace FinSight.GraphIntegration.Services;

/// <summary>
/// Wraps the Microsoft Graph SDK 5.x.
/// Uses ClientSecretCredential (service principal / client credentials flow)
/// to read calendars and store reports in SharePoint on behalf of the app.
/// Teams alerts go through TeamsNotifier: Graph doesn't let an app post channel messages.
/// </summary>
public class GraphService
{
    private const string NotConfigured = "not-configured";

    private readonly GraphServiceClient _graphClient;
    private readonly ILogger<GraphService> _log;

    /// <summary>False until Microsoft 365 credentials are supplied; callers skip the calendar.</summary>
    public bool IsConfigured { get; }

    public GraphService(IConfiguration config, ILogger<GraphService> log)
    {
        _log = log;
        // appsettings.json ships these as empty strings, which the credential rejects.
        string Setting(string key) =>
            config[$"MicrosoftGraph:{key}"] is { Length: > 0 } value ? value : NotConfigured;

        var tenantId = Setting("TenantId");
        var clientId = Setting("ClientId");
        var clientSecret = Setting("ClientSecret");
        IsConfigured = !new[] { tenantId, clientId, clientSecret }.Contains(NotConfigured);

        var credential = new ClientSecretCredential(
            tenantId:     tenantId,
            clientId:     clientId,
            clientSecret: clientSecret
        );

        _graphClient = new GraphServiceClient(credential, [
            "https://graph.microsoft.com/.default"
        ]);
    }

    // ── Calendar ──────────────────────────────────────────────────────────────

    /// <summary>
    /// Look up upcoming earnings-related events from the user's Microsoft 365 calendar.
    /// Needs the Calendars.ReadBasic application permission. Returns events containing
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

    private static string ExtractTickerFromSubject(string subject)
    {
        // Simple heuristic: look for 1-5 uppercase letters in brackets e.g. [AAPL]
        var match = System.Text.RegularExpressions.Regex.Match(subject, @"\[([A-Z]{1,5})\]");
        return match.Success ? match.Groups[1].Value : "UNKNOWN";
    }
}
