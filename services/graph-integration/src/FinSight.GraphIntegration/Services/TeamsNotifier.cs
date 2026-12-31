using System.Net.Http.Json;
using FinSight.GraphIntegration.Models;

namespace FinSight.GraphIntegration.Services;

/// <summary>
/// Posts cards to a Teams channel through a Workflows webhook ("When a Teams webhook request
/// is received"). Microsoft Graph can't do this for an app without a signed-in user: it allows
/// app-only channel messages for data migration only.
/// The webhook address contains a secret, so it must never be logged.
/// </summary>
public class TeamsNotifier(HttpClient http, IConfiguration config, ILogger<TeamsNotifier> log)
{
    public const double AlertThreshold = 7.0;

    private const int MaxTextLength = 3_000;   // Teams rejects messages over about 28 KB

    private readonly string _workflowUrl = config["Teams:WorkflowUrl"] ?? "";

    /// <summary>False until a workflow address is supplied; callers skip Teams posts.</summary>
    public bool IsConfigured => _workflowUrl.Length > 0;

    public async Task<bool> PostAlertAsync(RiskAlert alert, CancellationToken ct = default)
    {
        var sent = await PostCardAsync(
            $"{alert.AlertType}: {alert.CompanyName} ({alert.Ticker})",
            alert.Summary,
            [("Risk score", $"{alert.RiskScore:F1}/10 (illustrative)"), ("Risk factors", string.Join(", ", alert.RiskFactors))],
            ct);
        if (sent) AlertMetrics.TeamsSent.Add(1);
        return sent;
    }

    public Task<bool> PostAnalysisAsync(AgentAnalysisResult result, CancellationToken ct = default) =>
        PostCardAsync(
            $"Analysis: {result.Ticker ?? "Market"}",
            result.Answer,
            [("Question", result.Query), ("Agent", result.AgentUsed), ("Tools", string.Join(", ", result.ToolsInvoked))],
            ct);

    /// <summary>Returns false instead of throwing, so a Teams outage can't stop the caller's other work.</summary>
    private async Task<bool> PostCardAsync(
        string title, string text, (string Name, string Value)[] facts, CancellationToken ct)
    {
        if (!IsConfigured) return false;
        var message = new
        {
            type = "message",
            attachments = new[]
            {
                new
                {
                    contentType = "application/vnd.microsoft.card.adaptive",
                    contentUrl = (string?)null,
                    content = new Dictionary<string, object>
                    {
                        ["$schema"] = "http://adaptivecards.io/schemas/adaptive-card.json",
                        ["type"] = "AdaptiveCard",
                        ["version"] = "1.2",
                        ["body"] = new object[]
                        {
                            new { type = "TextBlock", text = title, weight = "Bolder", size = "Medium", wrap = true },
                            new { type = "TextBlock", text = Shorten(text), wrap = true },
                            new
                            {
                                type = "FactSet",
                                facts = facts.Where(f => f.Value.Length > 0)
                                    .Select(f => new { title = f.Name, value = Shorten(f.Value) }).ToArray(),
                            },
                        },
                    },
                },
            },
        };

        try
        {
            using var response = await http.PostAsJsonAsync(_workflowUrl, message, ct);
            if (response.IsSuccessStatusCode)
            {
                log.LogInformation("Teams message accepted: {Title}", title);
                return true;
            }
            log.LogWarning("Teams refused the message {Title}: HTTP {Status}", title, (int)response.StatusCode);
        }
        catch (Exception ex) when (!ct.IsCancellationRequested)
        {
            // The type only: an exception message could contain the address
            log.LogWarning("Teams could not be reached for {Title}: {Error}", title, ex.GetType().Name);
        }
        return false;
    }

    private static string Shorten(string text) =>
        text.Length <= MaxTextLength ? text : text[..MaxTextLength] + "…";
}
