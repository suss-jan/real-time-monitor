using Monitoring.Api.Configuration;
using Monitoring.Infrastructure.Adapters.Outbound;
using Microsoft.Extensions.Options;
using Monitoring.Api.Telemetry;
using Monitoring.Api.Workers;
using Monitoring.Application.Interfaces.Inbound;
using Monitoring.Application.Interfaces.Outbound;
using Monitoring.Application.Services;
using Monitoring.Domain.Monitoring;
using OpenTelemetry.Metrics;
using OpenTelemetry.Resources;
using OpenTelemetry.Trace;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddOptions<IngestionOptions>().BindConfiguration("Ingestion")
    .Validate(o => !string.IsNullOrWhiteSpace(o.DatabasePath) && o.PollIntervalMs > 0 &&
        o.LookbackSourceSeconds >= 0 && o.ReconciliationIntervalSeconds > 0 && o.CommandTimeoutSeconds > 0)
    .ValidateOnStart();
var ruleSettings = builder.Configuration.GetSection("Rules").Get<RuleSettings>() ?? new RuleSettings();
if (!double.IsFinite(ruleSettings.ReleaseThresholdPp) || ruleSettings.ReleaseThresholdPp <= 0 ||
    !double.IsFinite(ruleSettings.PriceThresholdPct) || ruleSettings.PriceThresholdPct <= 0 ||
    ruleSettings.QuoteMaxAgeSeconds <= 0) throw new InvalidOperationException("Invalid demo rule settings.");
builder.Services.AddSingleton(ruleSettings);
builder.Services.AddSingleton<AlgoMonitoringService>();
builder.Services.AddSingleton<IMonitoringIngestion>(sp => sp.GetRequiredService<AlgoMonitoringService>());
builder.Services.AddSingleton<IMonitoringQueries>(sp => sp.GetRequiredService<AlgoMonitoringService>());
builder.Services.AddSingleton<ISourceReader>(sp =>
{
    var options = sp.GetRequiredService<IOptions<IngestionOptions>>().Value;
    return new SqliteSource(options.DatabasePath, TimeSpan.FromSeconds(options.LookbackSourceSeconds),
        options.CommandTimeoutSeconds);
});
builder.Services.AddSingleton<IUpdatePublisher, SignalRPublisher>();
builder.Services.AddSingleton<MonitorTelemetry>();
builder.Services.AddHostedService<IngestionWorker>();
builder.Services.AddControllers();
builder.Services.AddSignalR();
builder.Services.AddProblemDetails();

var useOtlp = !string.IsNullOrWhiteSpace(builder.Configuration["OTEL_EXPORTER_OTLP_ENDPOINT"]);
builder.Services.AddOpenTelemetry().ConfigureResource(r => r.AddService("independent-algo-monitoring"))
    .WithMetrics(m =>
    {
        m.AddMeter(MonitorTelemetry.Name).AddAspNetCoreInstrumentation();
        if (useOtlp) m.AddOtlpExporter();
    })
    .WithTracing(t =>
    {
        t.AddSource(MonitorTelemetry.Name).AddAspNetCoreInstrumentation();
        if (useOtlp) t.AddOtlpExporter();
    });

var app = builder.Build();
app.UseExceptionHandler();
app.MapControllers();
app.MapHub<MonitoringHub>("/hubs/monitoring");
app.MapGet("/health/ready", (MonitorTelemetry t) => t.IsReady ? Results.Ok() : Results.StatusCode(503));
app.Run();

public partial class Program { }
