using Monitoring.Domain.Alerts;
using Monitoring.Domain.Entities;

namespace Monitoring.Domain.Monitoring;

public sealed record RuleSettings(double ReleaseThresholdPp = 10, double PriceThresholdPct = 2,
    bool AdverseOnly = false, int QuoteMaxAgeSeconds = 300);

public sealed record ReleaseEvaluation(long Expected, long Generated, double? ShortfallPp, AlertObservation Alert);
public sealed record PriceEvaluation(decimal? CurrentPrice, double? SignedMovePct, double? AdverseMovePct, AlertObservation Alert);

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

public static class PriceRule
{
    public static PriceEvaluation Evaluate(MonitoredTarget state, MarketQuote? quote,
        DateTimeOffset asOf, RuleSettings settings)
    {
        PriceEvaluation Missing(RuleOutcome outcome) =>
            new(null, null, null, new(AlertRule.Price, outcome, null, settings.PriceThresholdPct));

        if (state.IsTerminal || state.Metadata is null) return Missing(RuleOutcome.NotApplicable);
        var m = state.Metadata;
        if (m.ReferencePrice <= 0 || m.ReferenceAt > asOf || state.Parent is not { } p ||
            quote is null || quote.Price <= 0 || quote.ObservedAt > asOf ||
            asOf - quote.ObservedAt > TimeSpan.FromSeconds(settings.QuoteMaxAgeSeconds) ||
            quote.Symbol != p.Symbol || quote.Market != p.Market || quote.Currency != m.Currency ||
            m.ParentStatus != "Working" || p.Side is not ("Buy" or "Sell"))
            return Missing(RuleOutcome.Unavailable);
        var signed = (double)((quote.Price - m.ReferencePrice) / m.ReferencePrice * 100);
        var adverse = p.Side == "Buy" ? signed : -signed;
        var measured = settings.AdverseOnly ? adverse : Math.Abs(signed);
        return new(quote.Price, signed, adverse,
            new(AlertRule.Price, measured >= settings.PriceThresholdPct ? RuleOutcome.Breached : RuleOutcome.Healthy,
                measured, settings.PriceThresholdPct));
    }
}
