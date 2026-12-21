using AlgoMonitor.Application;
using AlgoMonitor.Domain;
using Xunit;

namespace AlgoMonitor.Tests.Application;

public class OrderStoreTests
{
    [Fact]
    public void Apply_ReturnsOnlyNetChangesPerKey()
    {
        var store = new OrderStore();
        var working = new TargetState(new(1, 1001), new(2026, 3, 18), new(9, 30), "Working");
        var filled = working with { SourceTime = new(9, 31), State = "Filled" };

        var added = Assert.Single(store.Apply([working, working]));
        Assert.Null(added.Previous);
        Assert.Equal(working, added.Current);

        var change = Assert.Single(store.Apply([filled, working]));
        Assert.Equal(working, change.Previous);
        Assert.Equal(filled, change.Current);
        Assert.Empty(store.Apply([working, filled]));
    }

    [Fact]
    public void Apply_CollapsesCorrectionsAndSkipsUnchangedKeys()
    {
        var store = new OrderStore();
        var a = new TargetState(new(1, 1001), new(2026, 3, 18), new(9, 30), "Working");
        var b = a with { Key = new(2, 1001) };
        store.Apply([a]);
        var final = b with { State = "Filled" };
        var change = Assert.Single(store.Apply([a with { State = "Filled" }, b, a, final]));
        Assert.Null(change.Previous);
        Assert.Equal(final, change.Current);
        Assert.Equal(a, store.GetTargetState(a.Key));
        Assert.Empty(store.Apply([]));
    }
    [Fact]
    public void Apply_SingleAndListShareState()
    {
        var store = new OrderStore();
        var a = new TargetState(new(1, 1001), new(2026, 3, 18), new(9, 30), "Working");
        var b = a with { State = "Filled", SourceTime = new(9, 31) };

        Assert.Null(Assert.Single(store.Apply(a)).Previous);
        var change = Assert.Single(store.Apply([a, b]));
        Assert.Equal(a, change.Previous);
        Assert.Equal(b, change.Current);
        Assert.Empty(store.Apply(b));
    }

    [Fact]
    public void Version_TracksChangedBatchesAndReplacements()
    {
        var store = new OrderStore();
        var id = store.InstanceId;
        Assert.NotEqual(Guid.Empty, id);
        Assert.NotEqual(id, new OrderStore().InstanceId);
        Assert.Equal(0, store.Version);
        var a = new TargetState(new(1, 1001), new(2026, 3, 18), new(9, 30), "Working");
        store.Apply([a, a with { Key = new(1, 1002) }]);
        Assert.Equal(1, store.Version);
        store.Apply(a);
        store.Apply([]);
        store.Apply(a with { SourceTime = new(9, 29) });
        store.Apply([a with { State = "Filled" }, a]);
        Assert.Equal(1, store.Version);
        store.Replace([]);
        store.Replace([]);
        Assert.Equal(3, store.Version);
        Assert.Equal(id, store.InstanceId);
    }
}
