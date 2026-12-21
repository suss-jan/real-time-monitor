using AlgoMonitor.Api;
using AlgoMonitor.Application;
using AlgoMonitor.Domain;
using Xunit;

namespace AlgoMonitor.Tests.Api;

public class OrderSnapshotTests
{
    [Fact]
    public void Snapshot_KeepsRowsAndVersionTogetherAfterReplacement()
    {
        var store = new OrderStore();
        var a = new TargetState(new(1, 1001), new(2026, 3, 18), new(9, 30), "Working");
        store.Apply(a);
        var snapshot = OrderSnapshot.From(store);
        store.Replace([]);
        Assert.Equal(store.InstanceId, snapshot.InstanceId);
        Assert.Equal(1, snapshot.Version);
        Assert.Equal(OrderRow.From(a), Assert.Single(snapshot.Orders));
        var next = OrderSnapshot.From(store);
        Assert.Equal(2, next.Version);
        Assert.Empty(next.Orders);
    }
}
