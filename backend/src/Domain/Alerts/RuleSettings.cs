namespace Monitoring.Domain.Alerts;

public sealed record RuleSettings(double ShortfallThresholdPp = 10, double PriceThresholdPct = 2,
    bool AdverseOnly = false, int QuoteMaxAgeSeconds = 300);
