using System.Net;
using System.Text.Json;
using Xunit;
using FluentAssertions;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Logging.Abstractions;
using FinSight.GraphIntegration.Data;
using FinSight.GraphIntegration.Models;
using FinSight.GraphIntegration.Services;

namespace FinSight.GraphIntegration.Tests;

public class TeamsNotifierTests : IDisposable
{
    private const string Url = "https://teams.test/workflow?sig=secret-signature";

    private readonly FinSightDbContext _db = new(new DbContextOptionsBuilder<FinSightDbContext>()
        .UseInMemoryDatabase(Guid.NewGuid().ToString()).Options);
    private readonly FakeTeams _teams = new();
    private readonly ListLogger _log = new();

    private TeamsNotifier Notifier(string url = Url) => new(new HttpClient(_teams), Config(url), _log);
    private AlertService Alerts() => new(_db, Config(Url), NullLogger<AlertService>.Instance);

    private static IConfiguration Config(string url) => new ConfigurationBuilder()
        .AddInMemoryCollection(new Dictionary<string, string?> { ["Teams:WorkflowUrl"] = url }).Build();

    private static RiskAlert Alert(double score = 8, int hoursAgo = 0) => new()
    {
        Ticker = "JPM", CompanyName = "JPMorgan Chase & Co.", AlertType = "HIGH_RISK", Summary = "Test summary",
        RiskScore = score, RiskFactors = ["credit risk"], DetectedAt = DateTime.UtcNow.AddHours(-hoursAgo),
    };

    private async Task Save(params RiskAlert[] alerts)
    {
        _db.RiskAlerts.AddRange(alerts);
        await _db.SaveChangesAsync();
    }

    [Fact]
    public async Task Alert_IsAccepted_InTheFormatMicrosoftDocuments()
    {
        (await Notifier().PostAlertAsync(Alert())).Should().BeTrue();
        _teams.Accepted.Should().ContainSingle().Which.Should()
            .Contain("JPMorgan Chase").And.Contain("credit risk").And.Contain("illustrative");
    }

    [Fact]
    public async Task LongAnswer_StaysUnderTheSizeLimit()
    {
        var result = new AgentAnalysisResult { Query = "q", AgentUsed = "a", Answer = new string('x', 100_000) };
        (await Notifier().PostAnalysisAsync(result)).Should().BeTrue();
    }

    [Fact]
    public async Task FailedAlert_IsSentByTheNextScan_AndOnlyOnce()
    {
        await Save(Alert());

        _teams.IsDown = true;
        (await Alerts().SendPendingTeamsAlertsAsync(Notifier())).Should().Be(0);
        _teams.IsDown = false;
        (await Alerts().SendPendingTeamsAlertsAsync(Notifier())).Should().Be(1);
        (await Alerts().SendPendingTeamsAlertsAsync(Notifier())).Should().Be(0);

        _teams.Accepted.Should().HaveCount(1);
        (await _db.RiskAlerts.SingleAsync()).TeamsNotified.Should().BeTrue();
    }

    [Fact]
    public async Task LowerRiskAndOldAlerts_AreNotSent()
    {
        await Save(Alert(score: 6.9), Alert(hoursAgo: 25));
        (await Alerts().SendPendingTeamsAlertsAsync(Notifier())).Should().Be(0);
    }

    [Fact]
    public async Task WithoutAnAddress_NothingIsSent()
    {
        await Save(Alert());
        (await Alerts().SendPendingTeamsAlertsAsync(Notifier(url: ""))).Should().Be(0);
        _teams.Requests.Should().Be(0);
    }

    [Fact]
    public async Task TheSecretAddress_IsNeverLogged()
    {
        _teams.IsDown = true;
        await Notifier().PostAlertAsync(Alert());
        _teams.IsDown = false;
        await Notifier().PostAlertAsync(Alert());
        _log.Lines.Should().HaveCount(2).And.NotContain(l => l.Contains("secret-signature") || l.Contains("teams.test"));
    }

    public void Dispose() => _db.Dispose();

    /// <summary>A stand-in for the Teams workflow that enforces the documented message format and size.</summary>
    private sealed class FakeTeams : HttpMessageHandler
    {
        public bool IsDown { get; set; }
        public int Requests { get; private set; }
        public List<string> Accepted { get; } = [];

        protected override async Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken ct)
        {
            Requests++;
            if (IsDown) throw new HttpRequestException($"Connection refused ({request.RequestUri})");
            var body = await request.Content!.ReadAsStringAsync(ct);
            if (body.Length > 28_000) return new HttpResponseMessage(HttpStatusCode.RequestEntityTooLarge);

            var message = JsonDocument.Parse(body).RootElement;
            var attachment = message.GetProperty("attachments")[0];
            var card = attachment.GetProperty("content");
            var valid = request.Method == HttpMethod.Post
                && message.GetProperty("type").GetString() == "message"
                && attachment.GetProperty("contentType").GetString() == "application/vnd.microsoft.card.adaptive"
                && card.GetProperty("type").GetString() == "AdaptiveCard"
                && card.GetProperty("version").GetString() is { Length: > 0 }
                && card.GetProperty("body").GetArrayLength() > 0;
            if (!valid) return new HttpResponseMessage(HttpStatusCode.BadRequest);
            Accepted.Add(JsonSerializer.Serialize(message, new JsonSerializerOptions
            {
                Encoder = System.Text.Encodings.Web.JavaScriptEncoder.UnsafeRelaxedJsonEscaping,
            }));
            return new HttpResponseMessage(HttpStatusCode.Accepted);
        }
    }

    private sealed class ListLogger : ILogger<TeamsNotifier>
    {
        public List<string> Lines { get; } = [];
        public IDisposable? BeginScope<TState>(TState state) where TState : notnull => null;
        public bool IsEnabled(LogLevel level) => true;
        public void Log<TState>(LogLevel level, EventId id, TState state, Exception? ex, Func<TState, Exception?, string> format) =>
            Lines.Add($"{format(state, ex)} {ex}");
    }
}
