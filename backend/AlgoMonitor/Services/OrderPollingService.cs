using AlgoMonitor.Api;
using AlgoMonitor.Configuration;
using AlgoMonitor.Application;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;

namespace AlgoMonitor.Services;

public sealed class OrderPollingService(
    PollingCoordinator coordinator,
    OrderPublisher publisher,
    IOptions<IngestionOptions> options,
    TimeProvider timeProvider,
    ILogger<OrderPollingService> logger) : BackgroundService
{
    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        var schedule = new ReconciliationSchedule(options.Value.Reconciliation, timeProvider.GetUtcNow());
        var interval = options.Value.Polling.IntervalMs;
        using var timer = interval > 0
            ? new PeriodicTimer(TimeSpan.FromMilliseconds(interval), timeProvider)
            : null;
        logger.LogInformation("Order polling started with interval {IntervalMs}ms", interval);
        try
        {
            while (!stoppingToken.IsCancellationRequested)
            {
                var now = timeProvider.GetUtcNow();
                if (schedule.IsDue(now))
                {
                    try
                    {
                        var reset = await coordinator.ReconcileAsync(stoppingToken);
                        schedule.MarkSuccessful(now);
                        await publisher.PublishAsync(reset, stoppingToken);
                        logger.LogInformation("Scheduled reconciliation completed");
                    }
                    catch (Exception ex) when (ex is TimeoutException or IOException or System.Data.Common.DbException)
                    {
                        logger.LogWarning(ex, "Reconciliation failed. Retrying in 5 seconds");
                        await Task.Delay(TimeSpan.FromSeconds(5), timeProvider, stoppingToken);
                        continue;
                    }
                }
                else
                {
                    var update = await coordinator.PollOnceAsync(stoppingToken);
                    await publisher.PublishAsync(update, stoppingToken);
                }

                if (timer is null)
                    await Task.Yield();
                else if (!await timer.WaitForNextTickAsync(stoppingToken))
                    break;
            }
        }
        catch (OperationCanceledException) when (stoppingToken.IsCancellationRequested)
        {
            // Normal shutdown.
        }
        logger.LogInformation("Order polling stopped");
    }
}
