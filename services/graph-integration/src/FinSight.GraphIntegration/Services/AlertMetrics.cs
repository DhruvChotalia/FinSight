using System.Diagnostics.Metrics;

namespace FinSight.GraphIntegration.Services;

/// <summary>Alert counters, exported to Prometheus as finsight_alerts_*_total.</summary>
public static class AlertMetrics
{
    public const string MeterName = "FinSight.GraphIntegration";

    private static readonly Meter Meter = new(MeterName);

    public static readonly Counter<long> Generated = Meter.CreateCounter<long>(
        "finsight.alerts.generated", description: "Total risk alerts generated");

    public static readonly Counter<long> TeamsSent = Meter.CreateCounter<long>(
        "finsight.alerts.teams_sent", description: "Total Microsoft Teams notifications sent");
}
