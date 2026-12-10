using Monitoring.Application.DTOs;
using Monitoring.Application.Services;
using Monitoring.Domain.Alerts;
using Monitoring.Domain.Entities;
using Xunit;

namespace Monitoring.UnitTests;

public sealed class PublicationBufferTests
{
    private static readonly DateTimeOffset Start = new(2030, 1, 2, 9, 30, 0, TimeSpan.Zero);

    private static (DeltaBatch Open, DeltaBatch Clear, DeltaBatch Heartbeat) Deltas()
    {
        var engine = new AlgoMonitoringService(new RuleSettings());
        var parent = new ParentOrder("DEMO-T", "DEMO-A", "HK", "VWAP", "Buy", 1000, Start);
        var schedule = new SchedulePoint("DEMO-S", parent.TargetId, Start, 500);
        var open = engine.Apply(new("demo", Start, [parent], [schedule], [], [], []));
        var child = new WorkOrder("DEMO-W", parent.TargetId, schedule.ScheduleId, 500, 20m, "New", Start);
        var clear = engine.Apply(new("demo", Start, [], [], [child], [], []));
        var heartbeat = engine.Apply(new("demo", Start.AddSeconds(1), [], [], [], [], []));
        return (open, clear, heartbeat);
    }

    [Fact]
    public async Task SlowConsumerAppliesBackpressureWithoutLosingOpenOrClear()
    {
        var buffer = new PublicationBuffer(1);
        var (open, clear, heartbeat) = Deltas();
        await buffer.EnqueueAsync(open);
        Assert.Equal(1, buffer.Count);
        using var timeout = new CancellationTokenSource(TimeSpan.FromSeconds(5));
        var blocked = buffer.EnqueueAsync(clear, timeout.Token).AsTask();
        Assert.False(blocked.IsCompleted);
        await using var reader = buffer.ReadAllAsync(timeout.Token).GetAsyncEnumerator();
        Assert.True(await reader.MoveNextAsync());
        Assert.Same(open, reader.Current);
        Assert.Equal("Open", Assert.Single(reader.Current.Alerts).State);
        await blocked;
        Assert.True(await reader.MoveNextAsync());
        Assert.Same(clear, reader.Current);
        Assert.Equal("Cleared", Assert.Single(reader.Current.Alerts).State);
        await buffer.EnqueueAsync(heartbeat, timeout.Token);
        Assert.True(await reader.MoveNextAsync());
        Assert.Same(heartbeat, reader.Current);
        Assert.Empty(reader.Current.Alerts);
    }

    [Fact]
    public async Task CancellationUnblocksAFullQueueWithoutDroppingItsExistingItem()
    {
        var buffer = new PublicationBuffer(1);
        var (open, clear, _) = Deltas();
        await buffer.EnqueueAsync(open);
        using var cancel = new CancellationTokenSource();
        var blocked = buffer.EnqueueAsync(clear, cancel.Token).AsTask();
        Assert.False(blocked.IsCompleted);
        cancel.Cancel();
        await Assert.ThrowsAnyAsync<OperationCanceledException>(async () => await blocked);
        Assert.Equal(1, buffer.Count);
        using var timeout = new CancellationTokenSource(TimeSpan.FromSeconds(5));
        await using var reader = buffer.ReadAllAsync(timeout.Token).GetAsyncEnumerator();
        Assert.True(await reader.MoveNextAsync());
        Assert.Same(open, reader.Current);
    }
}
