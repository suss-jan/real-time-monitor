using Monitoring.Application.DTOs;
using Monitoring.Application.Interfaces.Inbound;
using Monitoring.Domain.Entities;
using Monitoring.Domain.Monitoring;

namespace Monitoring.Application.Services;

/// <summary>Orchestrates domain updates and publishes consistent immutable-by-convention read models.</summary>
public sealed class ExecutionMonitoringService(RuleSettings settings) : IMonitoringEngine
{
    private readonly object _gate = new();
    private MonitoringState _state = new();
    private readonly Dictionary<string, TargetSummary> _rows = new(StringComparer.Ordinal);
    private readonly Dictionary<string, TargetDetail> _details = new(StringComparer.Ordinal);
    private readonly Dictionary<string, AlertDto> _alerts = new(StringComparer.Ordinal);
    private Snapshot? _snapshot;
    private long _revision;
    private string? _session;
    private bool _enriched;

    public Snapshot? GetSnapshot() => Volatile.Read(ref _snapshot);

    public DeltaBatch Apply(SourceBatch batch)
    {
        lock (_gate)
        {
            var reset = _session != batch.SessionId;
            if (reset)
            {
                _session = batch.SessionId;
                _revision = 0;
                _state = new MonitoringState();
                _rows.Clear(); _details.Clear(); _alerts.Clear();
                _enriched = false;
            }
            _enriched |= batch.Metadata.Count > 0;
            var dirty = _state.Apply(batch, TimeSpan.FromSeconds(settings.QuoteMaxAgeSeconds));
            var changedRows = new List<TargetSummary>();
            var changedDetails = new List<TargetDetail>();
            var changedAlerts = new List<AlertDto>();
            foreach (var id in dirty)
            {
                var state = _state.Get(id);
                if (state.Parent is not { } parent) continue;
                var release = ReleaseRule.Evaluate(state, batch.AsOf, settings);
                var price = PriceRule.Evaluate(state, _state.GetQuote(state), batch.AsOf, settings);
                UpdateAlert(id, "release", release.Late, release.ShortfallPp, settings.ReleaseThresholdPp,
                    batch.AsOf, changedAlerts);
                var observed = settings.AdverseOnly ? price.AdverseMovePct :
                    price.SignedMovePct is { } move ? Math.Abs(move) : (double?)null;
                UpdateAlert(id, "price", price.Breach, observed, settings.PriceThresholdPct,
                    batch.AsOf, changedAlerts);
                var m = state.Metadata;
                var openCount = CountOpen(id);
                var status = release.Late == true ? "Late" : price.Breach == true ? "At risk" :
                    openCount > 0 ? "Not evaluated" :
                    release.Late is not null || price.Breach is not null ? "On track" : "Not evaluated";
                var row = new TargetSummary(id, parent.Symbol, parent.Market, m?.Currency ?? "Unknown",
                    parent.Strategy, parent.Side, parent.Quantity, parent.CreatedAt, m?.StartAt, m?.EndAt,
                    m?.Client, m?.Account, m?.FlowType, m?.OrderType, m?.LimitPrice,
                    m?.MinParticipationPct, m?.MaxParticipationPct, m?.TargetParticipationPct,
                    m?.ParentStatus, state.Schedules.Count > 0 ? release.Expected : null,
                    release.Generated, release.ShortfallPp, state.WorkOrders.Count, m?.ReferencePrice,
                    price.CurrentPrice, price.SignedMovePct, price.AdverseMovePct,
                    m?.Currency == "USD" && price.CurrentPrice is { } current ? current * parent.Quantity : null,
                    status, openCount);
                if (!_rows.TryGetValue(id, out var old) || old != row)
                {
                    _rows[id] = row;
                    changedRows.Add(row);
                }

                var children = state.WorkOrders.OrderBy(w => w.GeneratedAt).ThenBy(w => w.WorkOrderId)
                    .Select(w => new WorkOrderDto(w.WorkOrderId, w.ScheduleId, w.GeneratedAt, w.Quantity, w.Price, w.Status)).ToArray();
                var schedules = state.Schedules.OrderBy(s => s.ExpectedAt).ThenBy(s => s.ScheduleId)
                    .Select(s => new ScheduleDto(s.ScheduleId, s.ExpectedAt, s.ExpectedQuantity)).ToArray();
                if (!_details.TryGetValue(id, out var detail) ||
                    !detail.WorkOrders.SequenceEqual(children) || !detail.Schedule.SequenceEqual(schedules))
                {
                    detail = new TargetDetail(id, children, schedules);
                    _details[id] = detail;
                    changedDetails.Add(detail);
                }
            }

            // Revisions advance on heartbeat even without row changes, enabling freshness checks.
            _revision++;
            var rows = _rows.Values.ToArray();
            var dashboard = Summarize(rows);
            var snapshot = new Snapshot(batch.SessionId, _revision, batch.AsOf, _enriched ? "enriched" : "base",
                rows, _details.Values.ToArray(), _alerts.Values.ToArray(), dashboard);
            Volatile.Write(ref _snapshot, snapshot);
            return new DeltaBatch(batch.SessionId, _revision, batch.AsOf, changedRows, Array.Empty<string>(),
                changedDetails, changedAlerts, dashboard);
        }
    }

    private int CountOpen(string id) =>
        new[] { id + ":release", id + ":price" }.Count(key =>
            _alerts.TryGetValue(key, out var alert) && alert.State == "Open");

    private void UpdateAlert(string id, string rule, bool? open, double? observed, double threshold,
        DateTimeOffset now, List<AlertDto> changed)
    {
        var key = id + ":" + rule;
        _alerts.TryGetValue(key, out var old);
        // Unavailable data does not prove recovery. Preserve a previous open condition.
        if (open is null || observed is null || (!open.Value && old is null)) return;
        var state = open.Value ? "Open" : "Cleared";
        if (old is not null && old.State == state && (!open.Value ||
            old.ObservedValue == observed.Value && old.Threshold == threshold)) return;
        var alert = new AlertDto(key, id, rule, rule == "release" ? "High" : "Review", state,
            observed.Value, threshold, rule == "release" ? "pp" : "%",
            open.Value && old?.State != "Open" ? now : old?.OpenedAt ?? now, now);
        _alerts[key] = alert;
        changed.Add(alert);
    }

    private DashboardSummary Summarize(TargetSummary[] rows)
    {
        var evaluated = rows.Count(r => r.MonitoringStatus != "Not evaluated");
        var knownLifecycle = rows.Length > 0 && rows.All(r => r.ParentStatus is not null);
        var knownNotional = rows.Length > 0 && rows.All(r => r.TotalNotionalUsd is not null);
        return new DashboardSummary(knownLifecycle ? rows.Count(r => r.ParentStatus == "Working") : null,
            rows.Length, null, knownNotional ? rows.Sum(r => r.TotalNotionalUsd) : null,
            rows.Count(r => r.MonitoringStatus == "Late"),
            _enriched ? rows.Count(r => r.MonitoringStatus == "At risk") : null,
            rows.Sum(r => r.OpenAlertCount), evaluated,
            evaluated > 0 ? 100d * rows.Count(r => r.MonitoringStatus == "On track") / evaluated : null,
            Group(rows, r => r.Market), Group(rows, r => r.Strategy));
    }

    private static GroupSummary[] Group(TargetSummary[] rows, Func<TargetSummary, string> key) =>
        rows.GroupBy(key).OrderBy(g => g.Key, StringComparer.Ordinal).Select(g => new GroupSummary(
            g.Key, g.Count(), g.Count(r => r.MonitoringStatus == "Late"),
            g.Count(r => r.MonitoringStatus == "At risk"), g.Sum(r => r.OpenAlertCount))).ToArray();
}
