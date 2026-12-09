using Monitoring.Domain.Entities;

namespace Monitoring.Domain.Monitoring;

public sealed class TargetState
{
    public ParentOrder? Parent { get; internal set; }
    public OrderMetadata? Metadata { get; internal set; }
    internal Dictionary<string, SchedulePoint> ScheduleIndex { get; } = new(StringComparer.Ordinal);
    internal Dictionary<string, WorkOrder> WorkOrderIndex { get; } = new(StringComparer.Ordinal);
    public IReadOnlyCollection<SchedulePoint> Schedules => ScheduleIndex.Values;
    public IReadOnlyCollection<WorkOrder> WorkOrders => WorkOrderIndex.Values;
}

/// <summary>Single-writer domain state. Mutable collections are never exposed to HTTP readers.</summary>
public sealed class MonitoringState
{
    private readonly Dictionary<string, TargetState> _targets = new(StringComparer.Ordinal);
    private readonly Dictionary<(string Symbol, string Market, string Currency), MarketQuote> _quotes = new();
    private readonly Dictionary<(string Symbol, string Market), HashSet<string>> _instrumentTargets = new();
    public DateTimeOffset? AsOf { get; private set; }
    public IEnumerable<string> TargetIds => _targets.Keys;
    public TargetState Get(string id) => _targets[id];

    public MarketQuote? GetQuote(TargetState state) =>
        state.Parent is { } p && state.Metadata is { } m &&
        _quotes.TryGetValue((p.Symbol, p.Market, m.Currency), out var quote) ? quote : null;

    private TargetState FindOrCreate(string id)
    {
        if (!_targets.TryGetValue(id, out var state))
            _targets.Add(id, state = new TargetState());
        return state;
    }

    public HashSet<string> Apply(SourceBatch batch, TimeSpan quoteMaxAge)
    {
        var dirty = new HashSet<string>(StringComparer.Ordinal);
        if (AsOf is { } previous && batch.AsOf < previous)
            throw new InvalidDataException("Source clock regressed within a session.");

        foreach (var parent in batch.Targets)
        {
            var state = FindOrCreate(parent.TargetId);
            if (state.Parent == parent) continue;
            if (state.Parent is { } old &&
                _instrumentTargets.TryGetValue((old.Symbol, old.Market), out var oldIds))
                oldIds.Remove(parent.TargetId);
            state.Parent = parent;
            var key = (parent.Symbol, parent.Market);
            if (!_instrumentTargets.TryGetValue(key, out var ids))
                _instrumentTargets.Add(key, ids = new HashSet<string>(StringComparer.Ordinal));
            ids.Add(parent.TargetId);
            dirty.Add(parent.TargetId);
        }

        foreach (var schedule in batch.Schedules)
        {
            var state = FindOrCreate(schedule.TargetId);
            if (state.ScheduleIndex.TryGetValue(schedule.ScheduleId, out var old) && old == schedule) continue;
            state.ScheduleIndex[schedule.ScheduleId] = schedule;
            dirty.Add(schedule.TargetId);
        }

        foreach (var order in batch.WorkOrders)
        {
            var state = FindOrCreate(order.TargetId);
            if (state.WorkOrderIndex.TryGetValue(order.WorkOrderId, out var old) && old == order) continue;
            state.WorkOrderIndex[order.WorkOrderId] = order;
            dirty.Add(order.TargetId);
        }

        foreach (var metadata in batch.Metadata)
        {
            var state = FindOrCreate(metadata.TargetId);
            if (state.Metadata == metadata) continue;
            state.Metadata = metadata;
            dirty.Add(metadata.TargetId);
        }

        foreach (var quote in batch.Quotes)
        {
            var key = (quote.Symbol, quote.Market, quote.Currency);
            if (_quotes.TryGetValue(key, out var old) &&
                (old.ObservedAt > quote.ObservedAt || old.ObservedAt == quote.ObservedAt &&
                 StringComparer.Ordinal.Compare(old.PriceId, quote.PriceId) >= 0)) continue;
            _quotes[key] = quote;
            if (_instrumentTargets.TryGetValue((quote.Symbol, quote.Market), out var ids))
                dirty.UnionWith(ids);
        }

        // Time-dependent rules must advance even if the feed stops producing child orders.
        // The initial demo scans only schedule/expiry boundaries; replace with a due-time
        // priority queue if profiling shows this scan dominates at larger parent counts.
        if (AsOf is { } from && from != batch.AsOf)
        {
            foreach (var (id, state) in _targets)
            {
                if (dirty.Contains(id)) continue;
                if (state.Schedules.Any(s => s.ExpectedAt > from && s.ExpectedAt <= batch.AsOf) ||
                    state.WorkOrders.Any(w => w.GeneratedAt > from && w.GeneratedAt <= batch.AsOf))
                    dirty.Add(id);
                var q = GetQuote(state);
                if (q is not null && q.ObservedAt + quoteMaxAge >= from &&
                    q.ObservedAt + quoteMaxAge < batch.AsOf)
                    dirty.Add(id);
            }
        }
        AsOf = batch.AsOf;
        return dirty;
    }
}
