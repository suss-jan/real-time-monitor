using Monitoring.Application.Services;
using Monitoring.Domain.Entities;
using Monitoring.Domain.Monitoring;
using Xunit;

namespace Monitoring.UnitTests;

public sealed class MonitoringTests
{
    private static readonly DateTimeOffset Start = new(2030, 1, 2, 9, 30, 0, TimeSpan.Zero);
    private static readonly ParentOrder Parent = new("DEMO-T", "FICTION-A", "HK", "VWAP", "Buy", 1000, Start);
    private static readonly SchedulePoint Schedule = new("DEMO-S", Parent.TargetId, Start.AddMinutes(10), 500);
    private static SourceBatch Batch(DateTimeOffset asOf, ParentOrder[]? parents = null,
        SchedulePoint[]? schedules = null, WorkOrder[]? orders = null, OrderMetadata[]? metadata = null,
        MarketQuote[]? quotes = null) => new("demo", asOf, parents ?? [], schedules ?? [],
            orders ?? [], metadata ?? [], quotes ?? []);

    [Fact]
    public void TimeAdvanceOpensLateAlertWithoutNewOrders()
    {
        var engine = new ExecutionMonitoringService(new RuleSettings());
        engine.Apply(Batch(Start, [Parent], [Schedule]));
        var delta = engine.Apply(Batch(Start.AddMinutes(10)));
        Assert.Single(delta.Upserts);
        Assert.Equal("Late", delta.Upserts[0].MonitoringStatus);
        Assert.Equal("Open", Assert.Single(delta.Alerts).State);
    }

    [Fact]
    public void DuplicateChildrenDoNotDoubleCountAndRecoveryClearsAlert()
    {
        var engine = new ExecutionMonitoringService(new RuleSettings());
        var now = Start.AddMinutes(10);
        engine.Apply(Batch(now, [Parent], [Schedule]));
        var child = new WorkOrder("DEMO-W", Parent.TargetId, Schedule.ScheduleId, 500, 20m, "New", now);
        var recovered = engine.Apply(Batch(now, orders: [child]));
        Assert.Equal("Cleared", Assert.Single(recovered.Alerts).State);
        Assert.Equal(500, Assert.Single(recovered.Upserts).GeneratedQuantity);
        var repeated = engine.Apply(Batch(now, orders: [child]));
        Assert.Empty(repeated.Upserts);
        Assert.Empty(repeated.Alerts);
        Assert.Equal(500, engine.GetSnapshot()!.Orders[0].GeneratedQuantity);
    }

    [Fact]
    public void OlderQuoteDoesNotOverwriteNewerPriceAndStaleQuoteIsUnavailable()
    {
        var engine = new ExecutionMonitoringService(new RuleSettings());
        var now = Start.AddMinutes(10);
        var metadata = new OrderMetadata(Parent.TargetId, "USD", 100m, Start, "Fictional", "DEMO-A",
            "Agency", "Limit", 100m, Start, Start.AddHours(5), null, null, null, "Working");
        var quote = new MarketQuote("DEMO-P2", Parent.Symbol, Parent.Market, "USD", now, 103m);
        engine.Apply(Batch(now, [Parent], metadata: [metadata], quotes: [quote]));
        Assert.Equal("At risk", engine.GetSnapshot()!.Orders[0].MonitoringStatus);
        engine.Apply(Batch(now, quotes: [quote with { PriceId = "DEMO-P1", ObservedAt = now.AddSeconds(-1), Price = 95m }]));
        Assert.Equal(103m, engine.GetSnapshot()!.Orders[0].MarketPrice);
        engine.Apply(Batch(now.AddMinutes(6)));
        Assert.Null(engine.GetSnapshot()!.Orders[0].PriceMovePct);
        Assert.Equal("Open", engine.GetSnapshot()!.Alerts[0].State);
    }
}
