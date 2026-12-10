using Monitoring.Domain.Entities;
using Monitoring.Domain.Monitoring;

namespace Monitoring.Domain.Alerts;

public sealed record PriceEvaluation(decimal? CurrentPrice, double? SignedMovePct, double? AdverseMovePct, AlertObservation Alert);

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
