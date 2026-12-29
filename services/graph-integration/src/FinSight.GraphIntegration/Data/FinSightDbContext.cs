using Microsoft.EntityFrameworkCore;
using FinSight.GraphIntegration.Models;

namespace FinSight.GraphIntegration.Data;

public class FinSightDbContext(DbContextOptions<FinSightDbContext> options) : DbContext(options)
{
    public DbSet<RiskAlert> RiskAlerts => Set<RiskAlert>();
    public DbSet<EarningsEvent> EarningsEvents => Set<EarningsEvent>();
    public DbSet<AgentAnalysisResult> AgentAnalysisResults => Set<AgentAnalysisResult>();

    protected override void OnModelCreating(ModelBuilder modelBuilder)
    {
        modelBuilder.Entity<RiskAlert>(e =>
        {
            e.HasKey(r => r.Id);
            e.HasIndex(r => r.Ticker);
            e.HasIndex(r => r.DetectedAt);
            e.HasIndex(r => r.AlertType);
            e.Property(r => r.RiskFactors)
             .HasColumnType("jsonb");
        });

        modelBuilder.Entity<EarningsEvent>(e =>
        {
            e.HasKey(ev => ev.Id);
            e.HasIndex(ev => ev.Ticker);
            e.HasIndex(ev => ev.EventDate);
        });

        modelBuilder.Entity<AgentAnalysisResult>(e =>
        {
            e.HasKey(r => r.Id);
            e.HasIndex(r => r.Ticker);
            e.HasIndex(r => r.CompletedAt);
            e.Property(r => r.ToolsInvoked)
             .HasColumnType("jsonb");
        });
    }
}
