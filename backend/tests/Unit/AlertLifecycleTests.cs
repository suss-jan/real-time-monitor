using Monitoring.Domain.Alerts;
using Xunit;

namespace Monitoring.UnitTests;

public sealed class AlertLifecycleTests
{
    private const string Target = "DEMO-T";
    private static readonly DateTimeOffset Start = new(2030, 1, 2, 9, 30, 0, TimeSpan.Zero);
    private static AlertObservation Observe(RuleOutcome outcome, double? value = null,
        AlertRule rule = AlertRule.ScheduleShortfall) => new(rule, outcome, value, 10);

    [Fact]
    public void HealthyUnavailableAndInapplicableDoNotCreateAlerts()
    {
        var book = new AlertLifecycle();
        Assert.Null(book.Observe(Target, Observe(RuleOutcome.Healthy, 0), Start));
        Assert.Null(book.Observe(Target, Observe(RuleOutcome.Unavailable), Start));
        Assert.Null(book.Observe(Target, Observe(RuleOutcome.NotApplicable), Start));
        Assert.Empty(book.Alerts);
    }

    [Fact]
    public void RepeatedBreachRetainsIdentityAndOpeningTime()
    {
        var book = new AlertLifecycle();
        var first = book.Observe(Target, Observe(RuleOutcome.Breached, 20), Start)!;
        Assert.Null(book.Observe(Target, Observe(RuleOutcome.Breached, 20), Start.AddSeconds(1)));
        var changed = book.Observe(Target, Observe(RuleOutcome.Breached, 25), Start.AddSeconds(2))!;
        Assert.Equal(first.AlertId, changed.AlertId);
        Assert.Equal(Start, changed.OpenedAt);
        Assert.Equal(Start.AddSeconds(2), changed.ChangedAt);
        Assert.Equal(1, book.CountOpen(Target));
    }

    [Fact]
    public void UnavailablePreservesBreachThenObservedRecoveryClearsAndReopens()
    {
        var book = new AlertLifecycle();
        var first = book.Observe(Target, Observe(RuleOutcome.Breached, 20), Start)!;
        Assert.Null(book.Observe(Target, Observe(RuleOutcome.Unavailable), Start.AddSeconds(1)));
        Assert.Equal(first, Assert.Single(book.Alerts));
        var cleared = book.Observe(Target, Observe(RuleOutcome.Healthy, 5), Start.AddSeconds(2))!;
        Assert.Equal(AlertState.Cleared, cleared.State);
        Assert.Equal(AlertClearReason.Recovered, cleared.ClearReason);
        Assert.Equal(0, book.CountOpen(Target));
        var reopened = book.Observe(Target, Observe(RuleOutcome.Breached, 22), Start.AddSeconds(3))!;
        Assert.Equal(first.AlertId, reopened.AlertId);
        Assert.Equal(Start.AddSeconds(3), reopened.OpenedAt);
        Assert.Null(reopened.ClearReason);
        Assert.Equal(1, book.CountOpen(Target));
    }

    [Fact]
    public void InapplicableClearsWithoutInventingRecoveryValue()
    {
        var book = new AlertLifecycle();
        book.Observe(Target, Observe(RuleOutcome.Breached, 20), Start);
        var cleared = book.Observe(Target, Observe(RuleOutcome.NotApplicable), Start.AddSeconds(1))!;
        Assert.Equal(AlertClearReason.NoLongerApplicable, cleared.ClearReason);
        Assert.Equal(AlertState.Cleared, cleared.State);
        Assert.Equal(20d, cleared.ObservedValue);
        Assert.Null(book.Observe(Target, Observe(RuleOutcome.NotApplicable), Start.AddSeconds(2)));
    }

    [Fact]
    public void RulesAndTargetsHaveIndependentAlertLifecycles()
    {
        var book = new AlertLifecycle();
        book.Observe(Target, Observe(RuleOutcome.Breached, 20), Start);
        book.Observe(Target, Observe(RuleOutcome.Breached, 15, AlertRule.Price), Start);
        book.Observe("DEMO-OTHER", Observe(RuleOutcome.Breached, 20), Start);
        book.Observe(Target, Observe(RuleOutcome.Healthy, 0), Start.AddSeconds(1));
        Assert.Equal(1, book.CountOpen(Target));
        Assert.Equal(1, book.CountOpen("DEMO-OTHER"));
        Assert.Equal(3, book.Alerts.Count());
    }
}
