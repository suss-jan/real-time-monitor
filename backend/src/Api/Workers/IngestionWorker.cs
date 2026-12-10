using System.Diagnostics;
using Microsoft.Extensions.Options;
using Monitoring.Api.Configuration;
using Monitoring.Api.Telemetry;
using Monitoring.Application.Interfaces.Inbound;
using Monitoring.Application.Interfaces.Outbound;
using Monitoring.Application.Services;

namespace Monitoring.Api.Workers;

public sealed class IngestionWorker(IMonitoringIngestion engine, ISourceReader source, PublicationBuffer buffer,
    IOptions<IngestionOptions> options, MonitorTelemetry telemetry,
    ILogger<IngestionWorker> logger) : BackgroundService
{
    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        await Task.Yield();
        var settings = options.Value;
        var cursor = new SourceCursor(null, null, null, null);
        var lastFull = 0L;
        try
        {
            while (!stoppingToken.IsCancellationRequested)
            {
                try
                {
                    using var activity = telemetry.Activities.StartActivity("monitor.poll");
                    var reconcile = lastFull == 0 ||
                        Stopwatch.GetElapsedTime(lastFull) >= TimeSpan.FromSeconds(settings.ReconciliationIntervalSeconds);
                    var started = Stopwatch.GetTimestamp();
                    var read = source.Read(cursor, reconcile);
                    telemetry.PollDuration.Record(Stopwatch.GetElapsedTime(started).TotalMilliseconds);
                    var rowsRead = read.Batch.Targets.Count + read.Batch.WorkOrders.Count +
                        read.Batch.Schedules.Count + read.Batch.Metadata.Count + read.Batch.Quotes.Count;
                    telemetry.SourceRows.Add(rowsRead);
                    (read.FullRead ? telemetry.FullReadRows : telemetry.IncrementalRows).Add(rowsRead);
                    started = Stopwatch.GetTimestamp();
                    var delta = engine.Apply(read.Batch);
                    telemetry.ApplyDuration.Record(Stopwatch.GetElapsedTime(started).TotalMilliseconds);
                    cursor = read.NextCursor;
                    if (reconcile) lastFull = Stopwatch.GetTimestamp();
                    telemetry.MarkSuccess();
                    telemetry.ChangedRows.Add(delta.Upserts.Count);

                    // FIFO preserves all generated deltas. Ingestion waits only on saturation,
                    // not on each transport call. Never silently drop an alert transition.
                    started = Stopwatch.GetTimestamp();
                    await buffer.EnqueueAsync(delta, stoppingToken);
                    telemetry.EnqueueDuration.Record(Stopwatch.GetElapsedTime(started).TotalMilliseconds);
                }
                catch (SourceUnavailableException ex)
                {
                    telemetry.Failures.Add(1);
                    logger.LogWarning(ex, "Source poll failed; retaining the last consistent snapshot.");
                    await Task.Delay(500, stoppingToken);
                }
                catch (InvalidDataException ex)
                {
                    telemetry.Failures.Add(1);
                    logger.LogWarning(ex, "Source batch rejected; retaining the last snapshot and cursor.");
                    await Task.Delay(500, stoppingToken);
                }
                await Task.Delay(settings.PollIntervalMs, stoppingToken);
            }
        }
        catch (OperationCanceledException) when (stoppingToken.IsCancellationRequested) { }
    }
}
