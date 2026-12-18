using AlgoMonitor.Application;
using AlgoMonitor.Application.Ports;
using AlgoMonitor.Domain;
using Xunit;

namespace AlgoMonitor.Tests.Application;

public class ReconciliationTests
{
    private static TargetState Row(int id, int minute, string state) =>
        new(new TargetKey(1, id), new DateOnly(2026, 12, 16), new TimeOnly(9, minute), state);

    [Fact]
    public void ReplaceDropsAbsentKeysAndUsesOnlySnapshotHistory()
    {
        var store = new OrderStore();
        store.Apply([Row(1, 55, "Filled"), Row(2, 50, "Working")]);
        store.Replace([Row(1, 30, "New"), Row(1, 30, "Working"), Row(1, 20, "New")]);
        Assert.Equal("Working", store.GetTargetState(new TargetKey(1, 1))?.State);
        Assert.Equal(1, store.TargetStateCount);
        store.Replace([]);
        Assert.Equal(0, store.TargetStateCount);
    }

    private sealed class Source : IOrderSource
    {
        public List<SourceCursor?> Requests { get; } = [];
        public Task<SourceBatch<TargetState>> GetTargetStatesAsync(
            SourceCursor? cursor, CancellationToken cancellationToken)
        {
            Requests.Add(cursor);
            SourceBatch<TargetState> batch = Requests.Count switch
            {
                1 => new([Row(1, 40, "Filled")], new SourceCursor("90")),
                2 => throw new TimeoutException(),
                3 => new([], cursor),
                4 => new([Row(2, 30, "Working")], new SourceCursor("2")),
                _ => new([Row(2, 31, "Filled")], new SourceCursor("3"))
            };
            return Task.FromResult(batch);
        }
    }

    [Fact]
    public async Task PollingResumesFromLastSuccessfulBaseline()
    {
        var source = new Source();
        var store = new OrderStore();
        var coordinator = new PollingCoordinator(source, store);
        await coordinator.PollOnceAsync(default);
        await Assert.ThrowsAsync<TimeoutException>(() => coordinator.ReconcileAsync(default));
        Assert.Equal("Filled", store.GetTargetState(new TargetKey(1, 1))?.State);
        await coordinator.PollOnceAsync(default);
        await coordinator.ReconcileAsync(default);
        Assert.Equal("Working", store.GetTargetState(new TargetKey(1, 2))?.State);
        await coordinator.PollOnceAsync(default);
        Assert.Equal(1, store.TargetStateCount);
        Assert.Equal("Filled", store.GetTargetState(new TargetKey(1, 2))?.State);
        Assert.Equal(new SourceCursor?[] { null, null, new("90"), null, new("2") }, source.Requests);
    }
}
