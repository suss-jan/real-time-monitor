using Monitoring.Domain.Entities;
using Monitoring.Domain.Monitoring;

namespace Monitoring.Domain.Alerts;

public sealed record ReleaseEvaluation(long Expected, long Generated, double? ShortfallPp, AlertObservation Alert);

public static class ReleaseRule
{
    /// <summary>Per-point schedule and gross generation proxy; never interprets quantities as fills.</summary>
    public static ReleaseEvaluation Evaluate(MonitoredTarget state, DateTimeOffset asOf, RuleSettings settings)
    {
        var expected = state.ExpectedQuantityAt(asOf);
        var generated = state.GeneratedQuantityAt(asOf);
        var outcome = state.IsTerminal ? RuleOutcome.NotApplicable :
            state.Parent is not { Quantity: > 0 } || state.Schedules.Count == 0 ||
            state.Metadata is { ParentStatus: not "Working" } ? RuleOutcome.Unavailable :
            expected == 0 ? RuleOutcome.NotApplicable : RuleOutcome.Healthy;
        double? shortfall = outcome == RuleOutcome.Healthy
            ? 100d * (expected - generated) / state.Parent!.Quantity : null;
        if (shortfall >= settings.ReleaseThresholdPp) outcome = RuleOutcome.Breached;
        return new(expected, generated, shortfall,
            new(AlertRule.Release, outcome, shortfall, settings.ReleaseThresholdPp));
    }
}
