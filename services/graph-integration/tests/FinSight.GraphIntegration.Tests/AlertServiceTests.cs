using Xunit;
using FluentAssertions;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using FinSight.GraphIntegration.Data;
using FinSight.GraphIntegration.Models;
using FinSight.GraphIntegration.Services;

namespace FinSight.GraphIntegration.Tests;

public class AlertServiceTests : IDisposable
{
    private readonly FinSightDbContext _db;
    private readonly AlertService _service;

    public AlertServiceTests()
    {
        var options = new DbContextOptionsBuilder<FinSightDbContext>()
            .UseInMemoryDatabase(databaseName: Guid.NewGuid().ToString())
            .Options;

        _db = new FinSightDbContext(options);

        var config = new ConfigurationBuilder()
            .AddInMemoryCollection(new Dictionary<string, string?>
            {
                ["AzureServiceBus:ConnectionString"] = "",
                ["AzureServiceBus:AlertQueueName"] = "test-queue",
            })
            .Build();

        _service = new AlertService(_db, config, NullLogger<AlertService>.Instance);
    }

    [Fact]
    public async Task GetRecentAlertsAsync_ReturnsAlertsWithinTimeWindow()
    {
        _db.RiskAlerts.AddRange(
            new RiskAlert { Ticker = "AAPL", CompanyName = "Apple", AlertType = "HIGH_RISK",
                Summary = "Test", RiskScore = 8.0, DetectedAt = DateTime.UtcNow.AddMinutes(-30) },
            new RiskAlert { Ticker = "TSLA", CompanyName = "Tesla", AlertType = "ELEVATED_RISK",
                Summary = "Test", RiskScore = 5.5, DetectedAt = DateTime.UtcNow.AddHours(-25) }
        );
        await _db.SaveChangesAsync();

        var alerts = await _service.GetRecentAlertsAsync(hours: 24);

        alerts.Should().HaveCount(1);
        alerts[0].Ticker.Should().Be("AAPL");
    }

    [Fact]
    public async Task GetRecentAlertsAsync_FiltersByTicker()
    {
        _db.RiskAlerts.AddRange(
            new RiskAlert { Ticker = "AAPL", CompanyName = "Apple", AlertType = "HIGH_RISK",
                Summary = "Test", RiskScore = 8.0 },
            new RiskAlert { Ticker = "JPM", CompanyName = "JPMorgan", AlertType = "ELEVATED_RISK",
                Summary = "Test", RiskScore = 6.0 }
        );
        await _db.SaveChangesAsync();

        var alerts = await _service.GetRecentAlertsAsync(ticker: "AAPL");

        alerts.Should().HaveCount(1);
        alerts[0].Ticker.Should().Be("AAPL");
    }

    private static RiskAlert ScanAlert(double score = 7.2, string type = "HIGH_RISK", params string[] factors) => new()
    {
        Ticker = "TSLA", CompanyName = "Tesla", AlertType = type, Summary = "Test",
        RiskScore = score, RiskFactors = factors.Length > 0 ? [.. factors] : ["a", "b"],
    };

    [Fact]
    public async Task IsRepeatAsync_FirstAlertForTicker_IsNotARepeat()
    {
        _db.RiskAlerts.Add(new RiskAlert { Ticker = "GS", CompanyName = "Goldman", AlertType = "HIGH_RISK",
            Summary = "Test", RiskScore = 7.2, RiskFactors = ["a", "b"] });
        await _db.SaveChangesAsync();

        (await _service.IsRepeatAsync(ScanAlert())).Should().BeFalse();
    }

    [Fact]
    public async Task IsRepeatAsync_UnchangedRisk_IsARepeatHoweverOldTheLastAlertIs()
    {
        var last = ScanAlert();
        last.DetectedAt = DateTime.UtcNow.AddDays(-3);
        _db.RiskAlerts.Add(last);
        await _db.SaveChangesAsync();

        (await _service.IsRepeatAsync(ScanAlert(factors: ["b", "a"]))).Should().BeTrue();
    }

    [Fact]
    public async Task IsRepeatAsync_ChangedScoreTypeOrFactors_IsNotARepeat()
    {
        _db.RiskAlerts.Add(ScanAlert());
        await _db.SaveChangesAsync();

        (await _service.IsRepeatAsync(ScanAlert(score: 7.5))).Should().BeFalse();
        (await _service.IsRepeatAsync(ScanAlert(type: "ELEVATED_RISK"))).Should().BeFalse();
        (await _service.IsRepeatAsync(ScanAlert(factors: ["a", "b", "c"]))).Should().BeFalse();
    }

    [Fact]
    public async Task IsRepeatAsync_ComparesWithTheLatestAlertOnly()
    {
        var older = ScanAlert();
        older.DetectedAt = DateTime.UtcNow.AddHours(-2);
        _db.RiskAlerts.AddRange(older, ScanAlert(score: 8.0));
        await _db.SaveChangesAsync();

        (await _service.IsRepeatAsync(ScanAlert())).Should().BeFalse();
    }

    [Fact]
    public async Task SaveAnalysisResultAsync_PersistsResult()
    {
        var result = new AgentAnalysisResult
        {
            Query = "What are AAPL risks?",
            Answer = "Credit risk and supply chain risk are primary concerns.",
            AgentUsed = "risk_analyst",
            Ticker = "AAPL",
            ContextChunksUsed = 6,
            ToolsInvoked = ["Graph.get_risk_profile", "Analysis.summarize_company"],
        };

        var saved = await _service.SaveAnalysisResultAsync(result);

        saved.Id.Should().NotBeEmpty();
        var fromDb = await _db.AgentAnalysisResults.FindAsync(saved.Id);
        fromDb.Should().NotBeNull();
        fromDb!.Query.Should().Be("What are AAPL risks?");
    }

    [Fact]
    public async Task GetRecentAnalysesAsync_ReturnsOrderedByDate()
    {
        _db.AgentAnalysisResults.AddRange(
            new AgentAnalysisResult { Query = "q1", Answer = "a1", AgentUsed = "planner",
                Ticker = "AAPL", CompletedAt = DateTime.UtcNow.AddMinutes(-10) },
            new AgentAnalysisResult { Query = "q2", Answer = "a2", AgentUsed = "risk_analyst",
                Ticker = "TSLA", CompletedAt = DateTime.UtcNow.AddMinutes(-5) }
        );
        await _db.SaveChangesAsync();

        var results = await _service.GetRecentAnalysesAsync();

        results.Should().HaveCount(2);
        results[0].Query.Should().Be("q2");   // most recent first
    }

    [Fact]
    public void RiskAlert_DefaultValues_AreCorrect()
    {
        var alert = new RiskAlert
        {
            Ticker = "MSFT",
            CompanyName = "Microsoft",
            AlertType = "HIGH_RISK",
            Summary = "Test alert",
            RiskScore = 7.5,
        };

        alert.Id.Should().NotBeEmpty();
        alert.TeamsNotified.Should().BeFalse();
        alert.EmailSent.Should().BeFalse();
        alert.RiskFactors.Should().BeEmpty();
        alert.DetectedAt.Should().BeCloseTo(DateTime.UtcNow, TimeSpan.FromSeconds(5));
    }

    public void Dispose() => _db.Dispose();
}
