using Monitoring.Domain.Alerts;
using Monitoring.Domain.Entities;
using Monitoring.Domain.Monitoring;
using Xunit;

namespace Monitoring.UnitTests;

public sealed class MonitoringRuleTests
{
    private static readonly DateTimeOffset Now = new(2030, 1, 2, 10, 0, 0, TimeSpan.Zero);
    private static readonly ParentOrder Parent = new("DEMO-T", "FICTION-A", "HK", "VWAP", "Buy", 1000, Now.AddMinutes(-30));
    private static readonly SchedulePoint Schedule = new("DEMO-S", Parent.TargetId, Now, 500);
    private static readonly OrderMetadata Metadata = new(Parent.TargetId, "USD", 100m, Now.AddMinutes(-30),
        "Fictional", "DEMO-ACCOUNT", "Agency", "Limit", 100m, Now.AddMinutes(-30), Now.AddHours(2),
        null, null, null, "Working");
    private static MonitoredTarget Target(ParentOrder? parent = null, SchedulePoint[]? schedules = null,
        WorkOrder[]? children = null, OrderMetadata? metadata = null)
    {
        var state = new MonitoringState();
        state.Apply(new SourceBatch("demo", Now, [parent ?? Parent], schedules ?? [], children ?? [],
            metadata is null ? [] : [metadata], []), TimeSpan.FromMinutes(5));
        return state.Get(Parent.TargetId);
    }

    [Theory]
    [InlineData("Buy", 103, true, RuleOutcome.Breached)]
    [InlineData("Buy", 97, true, RuleOutcome.Healthy)]
    [InlineData("Sell", 97, true, RuleOutcome.Breached)]
    [InlineData("Sell", 103, true, RuleOutcome.Healthy)]
    [InlineData("Sell", 103, false, RuleOutcome.Breached)]
    [InlineData("Buy", 102, false, RuleOutcome.Breached)]
    public void PriceMovementUsesOrderSideAndConfiguredMode(string side, int price, bool adverseOnly, RuleOutcome expected)
    {
        var state = Target(Parent with { Side = side }, metadata: Metadata);
        var quote = new MarketQuote("DEMO-P", Parent.Symbol, Parent.Market, "USD", Now, price);
        var result = PriceRule.Evaluate(state, quote, Now, new RuleSettings(AdverseOnly: adverseOnly));
        Assert.Equal(expected, result.Alert.Outcome);
    }

    [Fact]
    public void InvalidStaleFutureAndMismatchedQuotesAreUnavailable()
    {
        var target = Target(metadata: Metadata);
        var quote = new MarketQuote("DEMO-P", Parent.Symbol, Parent.Market, "USD", Now, 103m);
        MarketQuote?[] invalid = [null, quote with { Price = 0 }, quote with { Currency = "JPY" },
            quote with { Symbol = "FICTION-B" }, quote with { Market = "JP" },
            quote with { ObservedAt = Now.AddSeconds(1) }, quote with { ObservedAt = Now.AddSeconds(-301) }];
        foreach (var value in invalid)
        {
            var result = PriceRule.Evaluate(target, value, Now, new RuleSettings());
            Assert.Equal(RuleOutcome.Unavailable, result.Alert.Outcome);
            Assert.Null(result.SignedMovePct);
        }
        Assert.Equal(RuleOutcome.Breached, PriceRule.Evaluate(target, quote with
            { ObservedAt = Now.AddSeconds(-300) }, Now, new RuleSettings()).Alert.Outcome);
    }

    [Fact]
    public void MissingAndFutureSchedulesDifferFromAnActualShortfall()
    {
        Assert.Equal(RuleOutcome.Unavailable, ScheduleShortfallRule.Evaluate(Target(), Now, new()).Alert.Outcome);
        Assert.Equal(RuleOutcome.NotApplicable, ScheduleShortfallRule.Evaluate(
            Target(schedules: [Schedule with { ExpectedAt = Now.AddSeconds(1) }]), Now, new()).Alert.Outcome);
        Assert.Equal(RuleOutcome.Breached, ScheduleShortfallRule.Evaluate(Target(schedules: [Schedule]), Now, new()).Alert.Outcome);
    }

    [Fact]
    public void OverGenerationIsObservedRatherThanSilentlyClamped()
    {
        var order = new WorkOrder("DEMO-W", Parent.TargetId, Schedule.ScheduleId, 1200, 100m, "New", Now);
        var result = ScheduleShortfallRule.Evaluate(Target(schedules: [Schedule], children: [order]), Now, new());
        Assert.Equal(1200, result.Generated);
        Assert.Equal(-70d, result.ShortfallPp);
        Assert.Equal(RuleOutcome.Healthy, result.Alert.Outcome);
    }

    [Theory]
    [InlineData(RuleOutcome.Healthy, RuleOutcome.NotApplicable, 0, MonitoringStatus.OnTrack)]
    [InlineData(RuleOutcome.Healthy, RuleOutcome.Unavailable, 0, MonitoringStatus.NotEvaluated)]
    [InlineData(RuleOutcome.Breached, RuleOutcome.Breached, 2, MonitoringStatus.Late)]
    [InlineData(RuleOutcome.Unavailable, RuleOutcome.Breached, 1, MonitoringStatus.AtRisk)]
    [InlineData(RuleOutcome.NotApplicable, RuleOutcome.NotApplicable, 0, MonitoringStatus.NotEvaluated)]
    [InlineData(RuleOutcome.Healthy, RuleOutcome.NotApplicable, 1, MonitoringStatus.NotEvaluated)]
    public void MonitoringStatusDoesNotConfuseUnavailableWithRecovery(
        RuleOutcome schedule, RuleOutcome price, int open, MonitoringStatus expected) =>
        Assert.Equal(expected, MonitoringAssessment.Determine(schedule, price, open));
}
