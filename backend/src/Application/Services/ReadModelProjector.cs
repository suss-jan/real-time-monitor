using Monitoring.Application.DTOs;
using Monitoring.Domain.Alerts;
using Monitoring.Domain.Monitoring;

namespace Monitoring.Application.Services;

/// <summary>Converts domain observations and evaluations to the stable UI contract.</summary>
internal static class ReadModelProjector
{
    public static TargetSummary Target(MonitoredTarget state, ReleaseEvaluation release,
        PriceEvaluation price, int openCount)
    {
        var p = state.Parent ?? throw new InvalidOperationException("Cannot project an unknown parent.");
        var m = state.Metadata;
        var status = release.Alert.Outcome == RuleOutcome.Breached ? "Late" :
            price.Alert.Outcome == RuleOutcome.Breached ? "At risk" :
            openCount > 0 || release.Alert.Outcome == RuleOutcome.Unavailable ||
            price.Alert.Outcome == RuleOutcome.Unavailable ? "Not evaluated" :
            release.Alert.Outcome == RuleOutcome.Healthy || price.Alert.Outcome == RuleOutcome.Healthy
                ? "On track" : "Not evaluated";
        return new TargetSummary(p.TargetId, p.Symbol, p.Market, m?.Currency ?? "Unknown",
            p.Strategy, p.Side, p.Quantity, p.CreatedAt, m?.StartAt, m?.EndAt,
            m?.Client, m?.Account, m?.FlowType, m?.OrderType, m?.LimitPrice,
            m?.MinParticipationPct, m?.MaxParticipationPct, m?.TargetParticipationPct,
            m?.ParentStatus, state.Schedules.Count > 0 ? release.Expected : null,
            release.Generated, release.ShortfallPp, state.WorkOrders.Count, m?.ReferencePrice,
            price.CurrentPrice, price.SignedMovePct, price.AdverseMovePct,
            m?.Currency == "USD" && price.CurrentPrice is { } current ? current * p.Quantity : null,
            status, openCount);
    }

    public static TargetDetail Detail(MonitoredTarget state) => new(state.TargetId,
        Array.AsReadOnly(state.WorkOrders.OrderBy(w => w.GeneratedAt).ThenBy(w => w.WorkOrderId)
            .Select(w => new WorkOrderDto(w.WorkOrderId, w.ScheduleId, w.GeneratedAt, w.Quantity, w.Price, w.Status)).ToArray()),
        Array.AsReadOnly(state.Schedules.OrderBy(s => s.ExpectedAt).ThenBy(s => s.ScheduleId)
            .Select(s => new ScheduleDto(s.ScheduleId, s.ExpectedAt, s.ExpectedQuantity)).ToArray()));

    public static AlertDto Alert(MonitoringAlert alert) => new(alert.AlertId, alert.TargetId, alert.RuleKey,
        alert.Rule == AlertRule.Release ? "High" : "Review", alert.State.ToString(),
        alert.ObservedValue, alert.Threshold, alert.Rule == AlertRule.Release ? "pp" : "%",
        alert.OpenedAt, alert.ChangedAt, alert.ClearReason?.ToString());

    public static DashboardSummary Dashboard(TargetSummary[] rows, bool enriched)
    {
        var evaluated = rows.Count(r => r.MonitoringStatus != "Not evaluated");
        var knownLifecycle = rows.Length > 0 && rows.All(r => r.ParentStatus is not null);
        var knownNotional = rows.Length > 0 && rows.All(r => r.TotalNotionalUsd is not null);
        return new DashboardSummary(knownLifecycle ? rows.Count(r => r.ParentStatus == "Working") : null,
            rows.Length, null, knownNotional ? rows.Sum(r => r.TotalNotionalUsd) : null,
            rows.Count(r => r.MonitoringStatus == "Late"),
            enriched ? rows.Count(r => r.MonitoringStatus == "At risk") : null,
            rows.Sum(r => r.OpenAlertCount), evaluated,
            evaluated > 0 ? 100d * rows.Count(r => r.MonitoringStatus == "On track") / evaluated : null,
            Group(rows, r => r.Market), Group(rows, r => r.Strategy));
    }

    private static IReadOnlyList<GroupSummary> Group(TargetSummary[] rows, Func<TargetSummary, string> key) =>
        Array.AsReadOnly(rows.GroupBy(key).OrderBy(g => g.Key, StringComparer.Ordinal).Select(g => new GroupSummary(
            g.Key, g.Count(), g.Count(r => r.MonitoringStatus == "Late"),
            g.Count(r => r.MonitoringStatus == "At risk"), g.Sum(r => r.OpenAlertCount))).ToArray());
}
