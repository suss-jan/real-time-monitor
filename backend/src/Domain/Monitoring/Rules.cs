namespace Monitoring.Domain.Monitoring;

public sealed record RuleSettings(double ReleaseThresholdPp = 10, double PriceThresholdPct = 2,
    bool AdverseOnly = false, int QuoteMaxAgeSeconds = 300);

public sealed record ReleaseEvaluation(long Expected, long Generated, double? ShortfallPp, bool? Late);
public sealed record PriceEvaluation(decimal? CurrentPrice, double? SignedMovePct, double? AdverseMovePct, bool? Breach);

public static class ReleaseRule
{
    /// <summary>Per-point schedule and gross generation proxy; never interprets quantities as fills.</summary>
    public static ReleaseEvaluation Evaluate(TargetState state, DateTimeOffset asOf, RuleSettings settings)
    {
        var expected = state.Schedules.Where(s => s.ExpectedAt <= asOf).Sum(s => s.ExpectedQuantity);
        var generated = state.WorkOrders.Where(w => w.GeneratedAt <= asOf).Sum(w => w.Quantity);
        var eligible = state.Parent is { Quantity: > 0 } &&
            (state.Metadata is null || state.Metadata.ParentStatus == "Working");
        double? shortfall = eligible && expected > 0
            ? 100d * (expected - generated) / state.Parent!.Quantity : null;
        return new(expected, generated, shortfall, shortfall is null ? null : shortfall >= settings.ReleaseThresholdPp);
    }
}

public static class PriceRule
{
    public static PriceEvaluation Evaluate(TargetState state, Entities.MarketQuote? quote,
        DateTimeOffset asOf, RuleSettings settings)
    {
        if (state.Metadata is not { ReferencePrice: > 0 } m || state.Parent is null ||
            quote is null || quote.Price <= 0 || quote.ObservedAt > asOf ||
            asOf - quote.ObservedAt > TimeSpan.FromSeconds(settings.QuoteMaxAgeSeconds) ||
            m.ParentStatus != "Working") return new(null, null, null, null);
        var signed = (double)((quote.Price - m.ReferencePrice) / m.ReferencePrice * 100);
        var adverse = state.Parent.Side == "Buy" ? signed : -signed;
        var measured = settings.AdverseOnly ? adverse : Math.Abs(signed);
        return new(quote.Price, signed, adverse, measured >= settings.PriceThresholdPct);
    }
}
