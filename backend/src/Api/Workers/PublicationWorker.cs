using System.Diagnostics;
using Microsoft.Extensions.Options;
using Monitoring.Api.Configuration;
using Monitoring.Api.Telemetry;
using Monitoring.Application.Interfaces.Outbound;
using Monitoring.Application.Services;

namespace Monitoring.Api.Workers;

public sealed class PublicationWorker(PublicationBuffer buffer, IUpdatePublisher publisher,
    IOptions<PublicationOptions> options, MonitorTelemetry telemetry,
    ILogger<PublicationWorker> logger) : BackgroundService
{
    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        try
        {
            await foreach (var delta in buffer.ReadAllAsync(stoppingToken))
            {
                // Retry the same revision once, in order. Duplicate deliveries are harmless
                // to revision-aware consumers. A permanent transport failure is observable;
                // clients recover current state by snapshot, not historical alert transitions.
                var started = Stopwatch.GetTimestamp();
                try
                {
                    for (var attempt = 0; attempt < 2; attempt++)
                    {
                        using var timeout = CancellationTokenSource.CreateLinkedTokenSource(stoppingToken);
                        timeout.CancelAfter(TimeSpan.FromMilliseconds(options.Value.TimeoutMs));
                        try
                        {
                            await publisher.PublishAsync(delta, timeout.Token);
                            break;
                        }
                        catch (OperationCanceledException) when (stoppingToken.IsCancellationRequested) { throw; }
                        catch (Exception ex) when (!stoppingToken.IsCancellationRequested)
                        {
                            telemetry.Failures.Add(1);
                            if (attempt == 0)
                                logger.LogWarning(ex, "Publication failed; retrying revision {Revision}.", delta.Revision);
                            else
                            {
                                telemetry.PublicationLosses.Add(1);
                                logger.LogError(ex, "Publication failed twice for revision {Revision} in session {Session}; {Alerts} alert updates may not have reached clients. Snapshot recovery required.",
                                    delta.Revision, delta.SessionId, delta.Alerts.Count);
                            }
                        }
                    }
                }
                finally { telemetry.PublishDuration.Record(Stopwatch.GetElapsedTime(started).TotalMilliseconds); }
            }
        }
        catch (OperationCanceledException) when (stoppingToken.IsCancellationRequested) { }
    }
}
