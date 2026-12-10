using Monitoring.Application.Services;
using Monitoring.Domain.Alerts;
using Monitoring.Domain.Entities;
using Xunit;

namespace Monitoring.UnitTests;

public sealed class GenerationPendingTests
{
    [Fact]
    public void PendingGenerationIsAvailableWithoutClaimingActualActiveStatus()
    {
        var now = new DateTimeOffset(2030, 1, 2, 10, 0, 0, TimeSpan.Zero);
        var parent = new ParentOrder("A", "FICTION-A", "HK", "VWAP", "Buy", 1000, now);
        var other = parent with { TargetId = "B" };
        var schedule = new SchedulePoint("S", parent.TargetId, now, 1000);
        var engine = new AlgoMonitoringService(new RuleSettings());
        engine.Apply(new("demo", now, [parent, other], [schedule], [], [], []));
        var before = engine.GetSnapshot()!;
        Assert.Null(before.Dashboard.Active);
        Assert.Equal(2, before.Dashboard.GenerationPending);
        var child = new WorkOrder("W", parent.TargetId, schedule.ScheduleId, 1000, 20m, "New", now);
        engine.Apply(new("demo", now, [], [], [child], [], []));
        var after = engine.GetSnapshot()!;
        Assert.Null(after.Dashboard.Active);
        Assert.Equal(1, after.Dashboard.GenerationPending);
        Assert.Equal(2, after.Dashboard.Total);
        Assert.Equal(2, before.Dashboard.GenerationPending);
    }
}
