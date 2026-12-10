namespace Monitoring.Domain.Alerts;

public enum AlertRule { ScheduleShortfall, Price }
public enum RuleOutcome { Breached, Healthy, Unavailable, NotApplicable }
public enum AlertState { Open, Cleared }
public enum AlertClearReason { Recovered, NoLongerApplicable }

/// <summary>Rule evaluation is distinct from alert state. Unavailable is never recovery.</summary>
public sealed record AlertObservation(AlertRule Rule, RuleOutcome Outcome, double? ObservedValue, double Threshold);

public sealed record MonitoringAlert(string TargetId, AlertRule Rule, AlertState State,
    double ObservedValue, double Threshold, DateTimeOffset OpenedAt, DateTimeOffset ChangedAt,
    AlertClearReason? ClearReason)
{
    public string RuleKey => Rule switch
    {
        AlertRule.ScheduleShortfall => "schedule-shortfall",
        AlertRule.Price => "price",
        _ => throw new ArgumentOutOfRangeException(nameof(Rule)),
    };
    public string AlertId => TargetId + ":" + RuleKey;
}

/// <summary>Session-scoped alert lifecycle, independent of transport DTOs and UI.</summary>
public sealed class AlertLifecycle
{
    private readonly Dictionary<string, Dictionary<AlertRule, MonitoringAlert>> _byTarget =
        new(StringComparer.Ordinal);

    public IEnumerable<MonitoringAlert> Alerts => _byTarget.Values.SelectMany(a => a.Values);

    public int CountOpen(string targetId) =>
        _byTarget.TryGetValue(targetId, out var alerts) ? alerts.Values.Count(a => a.State == AlertState.Open) : 0;

    public MonitoringAlert? Observe(string targetId, AlertObservation observation, DateTimeOffset now)
    {
        if (observation.Outcome == RuleOutcome.Unavailable) return null;
        _byTarget.TryGetValue(targetId, out var alerts);
        MonitoringAlert? previous = null;
        alerts?.TryGetValue(observation.Rule, out previous);

        var isBreach = observation.Outcome == RuleOutcome.Breached;
        if (isBreach && observation.ObservedValue is null)
            throw new ArgumentException("A breach requires an observed value.", nameof(observation));
        if (!isBreach && previous?.State != AlertState.Open) return null;

        var nextState = isBreach ? AlertState.Open : AlertState.Cleared;
        var observed = observation.ObservedValue ?? previous!.ObservedValue;
        if (previous is not null && previous.State == nextState &&
            previous.ObservedValue == observed && previous.Threshold == observation.Threshold) return null;

        var reason = isBreach ? (AlertClearReason?)null :
            observation.Outcome == RuleOutcome.Healthy ? AlertClearReason.Recovered : AlertClearReason.NoLongerApplicable;
        var next = new MonitoringAlert(targetId, observation.Rule, nextState,
            observed, observation.Threshold,
            isBreach && previous?.State != AlertState.Open ? now : previous?.OpenedAt ?? now, now, reason);
        if (alerts is null) _byTarget.Add(targetId, alerts = new());
        alerts[observation.Rule] = next;
        return next;
    }
}
