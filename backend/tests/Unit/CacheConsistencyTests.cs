using Monitoring.Application.Services;
using Monitoring.Domain.Alerts;
using Monitoring.Domain.Entities;
using Monitoring.Domain.Monitoring;
using Xunit;

namespace Monitoring.UnitTests;

public sealed class CacheConsistencyTests
{
    private static readonly DateTimeOffset Start = new(2030, 1, 2, 9, 30, 0, TimeSpan.Zero);
    private static readonly ParentOrder Parent = new("DEMO-T", "DEMO-A", "HK", "VWAP", "Buy", 1000, Start);
    private static readonly SchedulePoint Schedule = new("DEMO-S", Parent.TargetId, Start.AddSeconds(10), 500);
    private static readonly WorkOrder Child = new("DEMO-W", Parent.TargetId, Schedule.ScheduleId, 200, 20m, "New", Start.AddSeconds(5));
    private static SourceBatch Batch(DateTimeOffset now, ParentOrder[]? parents = null,
        SchedulePoint[]? schedules = null, WorkOrder[]? children = null, string session = "demo") =>
        new(session, now, parents ?? [], schedules ?? [], children ?? [], [], []);

    [Fact]
    public void HeartbeatReusesUnchangedCollectionsAndDashboard()
    {
        var engine = new AlgoMonitoringService(new RuleSettings());
        engine.Apply(Batch(Start, [Parent], [Schedule], [Child]));
        var before = engine.GetSnapshot()!;
        var delta = engine.Apply(Batch(Start.AddSeconds(1)));
        var after = engine.GetSnapshot()!;
        Assert.Equal(before.Revision + 1, after.Revision);
        Assert.Empty(delta.Upserts);
        Assert.Same(before.Orders, after.Orders);
        Assert.Same(before.Details, after.Details);
        Assert.Same(before.Alerts, after.Alerts);
        Assert.Same(before.Dashboard, after.Dashboard);
    }

    [Fact]
    public void TimeAdvanceChangesSummaryWithoutRebuildingDetails()
    {
        var engine = new AlgoMonitoringService(new RuleSettings());
        engine.Apply(Batch(Start, [Parent], [Schedule], [Child]));
        var before = engine.GetSnapshot()!;
        engine.Apply(Batch(Start.AddSeconds(10)));
        var after = engine.GetSnapshot()!;
        Assert.Same(before.Details, after.Details);
        Assert.NotSame(before.Orders, after.Orders);
        Assert.Equal(0, Assert.Single(before.Orders).GeneratedQuantity);
        Assert.Equal(200, Assert.Single(after.Orders).GeneratedQuantity);
        Assert.Empty(before.Alerts);
        Assert.Equal("Open", Assert.Single(after.Alerts).State);
    }

    [Fact]
    public void DuplicateCorrectionLateArrivalAndFutureEffectiveMoveMatchFullSum()
    {
        var state = new MonitoringState();
        var late = Child with { WorkOrderId = "DEMO-LATE", GeneratedAt = Start.AddSeconds(1), Quantity = 100 };
        SourceBatch[] batches = [
            Batch(Start, [Parent], [Schedule], [Child]),
            Batch(Start.AddSeconds(5), children: [Child, Child]),
            Batch(Start.AddSeconds(6), children: [Child with { Quantity = 300 }, late]),
            Batch(Start.AddSeconds(7), schedules: [Schedule with { ExpectedAt = Start.AddSeconds(7), ExpectedQuantity = 600 }]),
            Batch(Start.AddSeconds(8), children: [Child with { GeneratedAt = Start.AddSeconds(12), Quantity = 350 }]),
            Batch(Start.AddSeconds(9), schedules: [Schedule with { ExpectedAt = Start.AddSeconds(15), ExpectedQuantity = 550 }]),
            Batch(Start.AddSeconds(12)),
            Batch(Start.AddSeconds(15)),
        ];
        foreach (var batch in batches)
        {
            state.Apply(batch, TimeSpan.FromMinutes(5));
            var t = state.Get(Parent.TargetId);
            Assert.Equal(t.Schedules.Where(s => s.ExpectedAt <= batch.AsOf).Sum(s => s.ExpectedQuantity), t.ExpectedQuantityAt(batch.AsOf));
            Assert.Equal(t.WorkOrders.Where(w => w.GeneratedAt <= batch.AsOf).Sum(w => w.Quantity), t.GeneratedQuantityAt(batch.AsOf));
        }
        var target = state.Get(Parent.TargetId);
        Assert.Equal(450, target.GeneratedQuantityAt(Start.AddSeconds(15)));
        Assert.Equal(100, target.GeneratedQuantityAt(Start.AddSeconds(4)));
        Assert.Equal(550, target.ExpectedQuantityAt(Start.AddSeconds(15)));
    }

    [Fact]
    public void SessionResetCannotReusePreviousCollections()
    {
        var engine = new AlgoMonitoringService(new RuleSettings());
        engine.Apply(Batch(Start.AddSeconds(10), [Parent], [Schedule], [Child]));
        var before = engine.GetSnapshot()!;
        engine.Apply(Batch(Start, session: "next"));
        var after = engine.GetSnapshot()!;
        Assert.Equal(1, after.Revision);
        Assert.Empty(after.Orders);
        Assert.Empty(after.Details);
        Assert.Empty(after.Alerts);
        Assert.Single(before.Orders);
        Assert.Single(before.Details);
        Assert.Single(before.Alerts);
    }

    [Fact]
    public void DetailCorrectionDoesNotMutateAnEarlierSnapshot()
    {
        var engine = new AlgoMonitoringService(new RuleSettings());
        var now = Start.AddSeconds(10);
        engine.Apply(Batch(now, [Parent], [Schedule], [Child]));
        var before = engine.GetSnapshot()!;
        engine.Apply(Batch(now, children: [Child with { Price = 22m }]));
        var after = engine.GetSnapshot()!;
        Assert.Same(before.Orders, after.Orders);
        Assert.Same(before.Dashboard, after.Dashboard);
        Assert.Equal(20m, Assert.Single(Assert.Single(before.Details).WorkOrders).Price);
        Assert.Equal(22m, Assert.Single(Assert.Single(after.Details).WorkOrders).Price);
    }
}
