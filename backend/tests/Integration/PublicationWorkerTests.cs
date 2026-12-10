using Microsoft.Extensions.Logging.Abstractions;
using Microsoft.Extensions.Options;
using Monitoring.Api.Configuration;
using Monitoring.Api.Telemetry;
using Monitoring.Api.Workers;
using Monitoring.Application.DTOs;
using Monitoring.Application.Interfaces.Outbound;
using Monitoring.Application.Services;
using Monitoring.Domain.Alerts;
using Monitoring.Domain.Entities;
using Xunit;

namespace Monitoring.IntegrationTests;

public sealed class PublicationWorkerTests
{
    private sealed class ControlledPublisher : IUpdatePublisher
    {
        private int _calls;
        public List<long> Revisions { get; } = [];
        public List<string> AlertStates { get; } = [];
        public TaskCompletionSource Started { get; } = new(TaskCreationOptions.RunContinuationsAsynchronously);
        public TaskCompletionSource Release { get; } = new(TaskCreationOptions.RunContinuationsAsynchronously);
        public TaskCompletionSource Finished { get; } = new(TaskCreationOptions.RunContinuationsAsynchronously);

        public async Task PublishAsync(DeltaBatch delta, CancellationToken cancellationToken)
        {
            Revisions.Add(delta.Revision);
            AlertStates.AddRange(delta.Alerts.Select(a => a.State));
            if (Interlocked.Increment(ref _calls) == 1)
            {
                Started.TrySetResult();
                await Release.Task.WaitAsync(cancellationToken);
                throw new IOException("Synthetic transient send failure.");
            }
            if (delta.Revision == 2) Finished.TrySetResult();
        }
    }

    [Fact]
    public async Task IngestionCanQueueRecoveryWhileSendIsPendingAndRetryPreservesOrder()
    {
        var buffer = new PublicationBuffer(2);
        var publisher = new ControlledPublisher();
        using var telemetry = new MonitorTelemetry(buffer);
        using var worker = new PublicationWorker(buffer, publisher,
            Options.Create(new PublicationOptions { TimeoutMs = 10_000 }),
            telemetry, NullLogger<PublicationWorker>.Instance);
        using var timeout = new CancellationTokenSource(TimeSpan.FromSeconds(15));
        await worker.StartAsync(timeout.Token);
        try
        {
            var engine = new AlgoMonitoringService(new RuleSettings());
            var now = new DateTimeOffset(2030, 1, 2, 9, 30, 0, TimeSpan.Zero);
            var parent = new ParentOrder("DEMO-T", "DEMO-A", "HK", "VWAP", "Buy", 1000, now);
            var schedule = new SchedulePoint("DEMO-S", parent.TargetId, now, 500);
            var open = engine.Apply(new("demo", now, [parent], [schedule], [], [], []));
            await buffer.EnqueueAsync(open, timeout.Token);
            await publisher.Started.Task.WaitAsync(timeout.Token);
            var child = new WorkOrder("DEMO-W", parent.TargetId, schedule.ScheduleId, 500, 20m, "New", now);
            var clear = engine.Apply(new("demo", now, [], [], [child], [], []));
            await buffer.EnqueueAsync(clear, timeout.Token);
            Assert.Equal(1, buffer.Count);
            Assert.Equal("Cleared", Assert.Single(engine.GetSnapshot()!.Alerts).State);
            publisher.Release.TrySetResult();
            await publisher.Finished.Task.WaitAsync(timeout.Token);
            Assert.Equal(new long[] { 1, 1, 2 }, publisher.Revisions);
            Assert.Equal(new[] { "Open", "Open", "Cleared" }, publisher.AlertStates);
        }
        finally
        {
            publisher.Release.TrySetResult();
            await worker.StopAsync(CancellationToken.None);
        }
    }
}
