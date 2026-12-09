using System.Diagnostics;
using Microsoft.Data.Sqlite;
using Microsoft.Extensions.Options;
using Monitoring.Api.Configuration;
using Monitoring.Api.Telemetry;
using Monitoring.Application.Interfaces.Inbound;
using Monitoring.Application.Interfaces.Outbound;
using Monitoring.Infrastructure.Adapters.Inbound;

namespace Monitoring.Api.Workers;

public sealed class IngestionWorker(IMonitoringEngine engine, IUpdatePublisher publisher,
    IOptions<IngestionOptions> options, MonitorTelemetry telemetry,
    ILogger<IngestionWorker> logger) : BackgroundService
{
    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        await Task.Yield();
        var settings = options.Value;
        var cursor = new SourceCursor(null, null, null, null);
        var lastFull = 0L;
        SqliteSource? source = null;
        try
        {
            while (!stoppingToken.IsCancellationRequested)
            {
                try
                {
                    using var activity = telemetry.Activities.StartActivity("monitor.poll");
                    source ??= new SqliteSource(settings.DatabasePath,
                        TimeSpan.FromSeconds(settings.LookbackSourceSeconds), settings.CommandTimeoutSeconds);
                    var reconcile = lastFull == 0 ||
                        Stopwatch.GetElapsedTime(lastFull) >= TimeSpan.FromSeconds(settings.ReconciliationIntervalSeconds);
                    var started = Stopwatch.GetTimestamp();
                    var read = source.Read(cursor, reconcile);
                    telemetry.PollDuration.Record(Stopwatch.GetElapsedTime(started).TotalMilliseconds);
                    telemetry.SourceRows.Add(read.Batch.Targets.Count + read.Batch.WorkOrders.Count +
                        read.Batch.Schedules.Count + read.Batch.Metadata.Count + read.Batch.Quotes.Count);
                    started = Stopwatch.GetTimestamp();
                    var delta = engine.Apply(read.Batch);
                    telemetry.ApplyDuration.Record(Stopwatch.GetElapsedTime(started).TotalMilliseconds);
                    cursor = read.NextCursor;
                    if (reconcile) lastFull = Stopwatch.GetTimestamp();
                    telemetry.MarkSuccess();
                    telemetry.ChangedRows.Add(delta.Upserts.Count);

                    // A bounded publication wait prevents a slow client from blocking ingestion indefinitely.
                    // A missed revision is recovered by the client's snapshot protocol.
                    using var publication = CancellationTokenSource.CreateLinkedTokenSource(stoppingToken);
                    publication.CancelAfter(TimeSpan.FromMilliseconds(500));
                    started = Stopwatch.GetTimestamp();
                    try { await publisher.PublishAsync(delta, publication.Token); }
                    catch (OperationCanceledException) when (!stoppingToken.IsCancellationRequested)
                    {
                        telemetry.Failures.Add(1);
                        logger.LogWarning("Publication exceeded demo timeout; clients must resynchronize.");
                    }
                    finally { telemetry.PublishDuration.Record(Stopwatch.GetElapsedTime(started).TotalMilliseconds); }
                }
                catch (SqliteException ex)
                {
                    telemetry.Failures.Add(1);
                    logger.LogWarning(ex, "Source poll failed; retaining the last consistent snapshot.");
                    source?.Dispose(); source = null;
                    await Task.Delay(500, stoppingToken);
                }
                await Task.Delay(settings.PollIntervalMs, stoppingToken);
            }
        }
        catch (OperationCanceledException) when (stoppingToken.IsCancellationRequested) { }
        finally { source?.Dispose(); }
    }
}
