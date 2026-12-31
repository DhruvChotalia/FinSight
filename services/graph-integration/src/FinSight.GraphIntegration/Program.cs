using Microsoft.EntityFrameworkCore;
using Npgsql;
using OpenTelemetry.Resources;
using OpenTelemetry.Trace;
using OpenTelemetry.Metrics;
using FinSight.GraphIntegration.Data;
using FinSight.GraphIntegration.Hubs;
using FinSight.GraphIntegration.Services;

var builder = WebApplication.CreateBuilder(args);

// ── Configuration ─────────────────────────────────────────────────────────────
builder.Configuration
    .AddJsonFile("appsettings.json", optional: false)
    .AddEnvironmentVariables();

// ── Services ──────────────────────────────────────────────────────────────────

// PostgreSQL via EF Core. Npgsql 8 needs dynamic JSON switched on explicitly to
// read and write the List<string> properties stored as jsonb.
var postgres = new NpgsqlDataSourceBuilder(builder.Configuration.GetConnectionString("Postgres"))
    .EnableDynamicJson()
    .Build();
builder.Services.AddDbContext<FinSightDbContext>(options => options.UseNpgsql(postgres));

// Microsoft Graph + application services
builder.Services.AddSingleton<GraphService>();
builder.Services.AddScoped<AlertService>();

// Teams alerts. .NET 8 logs full request addresses, and this one contains a secret.
builder.Services.AddHttpClient<TeamsNotifier>(http => http.Timeout = TimeSpan.FromSeconds(15)).RemoveAllLoggers();

// HTTP client factory for downstream service calls
builder.Services.AddHttpClient();

// SignalR real-time hub
builder.Services.AddSignalR();

// Background service: polls risk profiles, fires alerts
builder.Services.AddHostedService<AgentTriggerService>();

// ASP.NET Core
builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen(c =>
{
    c.SwaggerDoc("v1", new() { Title = "FinSight Graph Integration", Version = "v1" });
});

// Layer 9: OpenTelemetry tracing + Prometheus metrics
var otelEndpoint = builder.Configuration["OTEL_EXPORTER_OTLP_ENDPOINT"] ?? "http://jaeger:4317";
builder.Services.AddOpenTelemetry()
    .ConfigureResource(r => r.AddService("graph-integration", serviceVersion: "1.0.0"))
    .WithTracing(t => t
        .AddAspNetCoreInstrumentation()
        .AddHttpClientInstrumentation()
        .AddOtlpExporter(o => o.Endpoint = new Uri(otelEndpoint)))
    .WithMetrics(m => m
        .AddAspNetCoreInstrumentation()
        .AddHttpClientInstrumentation()
        .AddMeter(AlertMetrics.MeterName)
        .AddPrometheusExporter());

// CORS for React dashboard on port 3000
builder.Services.AddCors(options =>
    options.AddDefaultPolicy(policy =>
        policy.WithOrigins("http://localhost:3000")
              .AllowAnyHeader()
              .AllowAnyMethod()
              .AllowCredentials()));   // required for SignalR

var app = builder.Build();

// ── Middleware ─────────────────────────────────────────────────────────────────
if (app.Environment.IsDevelopment())
{
    app.UseSwagger();
    app.UseSwaggerUI();
}

app.UseCors();
app.UseOpenTelemetryPrometheusScrapingEndpoint();  // exposes /metrics
app.MapControllers();
app.MapHub<FinSightHub>("/hubs/finsight");
app.MapGet("/health", () => Results.Ok(new { status = "ok", service = "graph-integration" }));

// ── Database migration on startup ─────────────────────────────────────────────
using (var scope = app.Services.CreateScope())
{
    var db = scope.ServiceProvider.GetRequiredService<FinSightDbContext>();
    await db.Database.MigrateAsync();
}

// Export the alert counters from startup so rate() sees the first real increment.
AlertMetrics.Generated.Add(0);
AlertMetrics.TeamsSent.Add(0);

app.Run();
