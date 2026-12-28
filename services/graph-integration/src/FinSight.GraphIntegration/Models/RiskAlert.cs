namespace FinSight.GraphIntegration.Models;

public class RiskAlert
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public required string Ticker { get; set; }
    public required string CompanyName { get; set; }
    public required string AlertType { get; set; }       // HIGH_RISK | REGULATORY | NEWS_SPIKE
    public required string Summary { get; set; }
    public double RiskScore { get; set; }
    public List<string> RiskFactors { get; set; } = [];
    public DateTime DetectedAt { get; set; } = DateTime.UtcNow;
    public bool TeamsNotified { get; set; }
    public bool EmailSent { get; set; }
}

public class EarningsEvent
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public required string Ticker { get; set; }
    public required string CompanyName { get; set; }
    public DateTime EventDate { get; set; }
    public required string EventType { get; set; }       // EARNINGS_CALL | INVESTOR_DAY | SEC_FILING
    public string? TeamsEventId { get; set; }
    public string? CalendarEventId { get; set; }
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
}

public class AgentAnalysisResult
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public required string Query { get; set; }
    public required string Answer { get; set; }
    public required string AgentUsed { get; set; }
    public string? Ticker { get; set; }
    public int ContextChunksUsed { get; set; }
    public DateTime CompletedAt { get; set; } = DateTime.UtcNow;
    public List<string> ToolsInvoked { get; set; } = [];
}

public class NotificationRequest
{
    public required string ChannelId { get; set; }
    public required string Title { get; set; }
    public required string Body { get; set; }
    public string Urgency { get; set; } = "normal";      // normal | urgent
}
