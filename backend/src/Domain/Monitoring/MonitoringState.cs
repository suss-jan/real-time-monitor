using Monitoring.Domain.Entities;

namespace Monitoring.Domain.Monitoring;

/// <summary>Single-writer session index; entities own their observations.</summary>
public sealed class MonitoringState
{
    private readonly Dictionary<string, MonitoredTarget> _targets = new(StringComparer.Ordinal);
    private readonly Dictionary<(string Symbol, string Market, string Currency), MarketQuote> _quotes = new();
    private readonly Dictionary<(string Symbol, string Market), HashSet<string>> _instrumentTargets = new();
    private readonly Dictionary<string, string> _childOwners = new(StringComparer.Ordinal);
    private readonly Dictionary<string, string> _scheduleOwners = new(StringComparer.Ordinal);
    public DateTimeOffset? AsOf { get; private set; }
    public IEnumerable<string> TargetIds => _targets.Keys;
    public MonitoredTarget Get(string id) => _targets[id];

    public MarketQuote? GetQuote(MonitoredTarget state) =>
        state.Parent is { } p && state.Metadata is { } m &&
        _quotes.TryGetValue((p.Symbol, p.Market, m.Currency), out var quote) ? quote : null;

    private MonitoredTarget FindOrCreate(string id)
    {
        if (!_targets.TryGetValue(id, out var state))
            _targets.Add(id, state = new MonitoredTarget(id));
        return state;
    }

    public HashSet<string> Apply(SourceBatch batch, TimeSpan quoteMaxAge)
    {
        if (AsOf is { } previous && batch.AsOf < previous)
            throw new InvalidDataException("Source clock regressed within a session.");

        // Validate the entire batch before modifying any state. A child may arrive before
        // its parent or schedule, but its identity must never migrate to another target.
        ValidateOwnership(batch);
        var dirty = new HashSet<string>(StringComparer.Ordinal);
        foreach (var parent in batch.Targets)
        {
            var state = FindOrCreate(parent.TargetId);
            var old = state.Parent;
            if (!state.Observe(parent)) continue;
            if (old is not null && _instrumentTargets.TryGetValue((old.Symbol, old.Market), out var oldIds))
                oldIds.Remove(parent.TargetId);
            var key = (parent.Symbol, parent.Market);
            if (!_instrumentTargets.TryGetValue(key, out var ids))
                _instrumentTargets.Add(key, ids = new HashSet<string>(StringComparer.Ordinal));
            ids.Add(parent.TargetId);
            dirty.Add(parent.TargetId);
        }

        foreach (var schedule in batch.Schedules)
        {
            _scheduleOwners[schedule.ScheduleId] = schedule.TargetId;
            if (FindOrCreate(schedule.TargetId).Observe(schedule)) dirty.Add(schedule.TargetId);
        }

        foreach (var order in batch.WorkOrders)
        {
            _childOwners[order.WorkOrderId] = order.TargetId;
            _scheduleOwners[order.ScheduleId] = order.TargetId;
            if (FindOrCreate(order.TargetId).Observe(order)) dirty.Add(order.TargetId);
        }

        foreach (var metadata in batch.Metadata)
            if (FindOrCreate(metadata.TargetId).Observe(metadata)) dirty.Add(metadata.TargetId);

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

        // Time-dependent rules also run when no new child orders arrive.
        // Keep the scan until profiling justifies a due-time index.
        if (AsOf is { } from && from != batch.AsOf)
        {
            foreach (var (id, state) in _targets)
            {
                if (dirty.Contains(id)) continue;
                if (state.Schedules.Any(s => s.ExpectedAt > from && s.ExpectedAt <= batch.AsOf) ||
                    state.WorkOrders.Any(w => w.GeneratedAt > from && w.GeneratedAt <= batch.AsOf) ||
                    state.Metadata is { } m && m.ReferenceAt > from && m.ReferenceAt <= batch.AsOf)
                    dirty.Add(id);
                var q = GetQuote(state);
                if (q is not null && (q.ObservedAt > from && q.ObservedAt <= batch.AsOf ||
                    q.ObservedAt + quoteMaxAge >= from && q.ObservedAt + quoteMaxAge < batch.AsOf))
                    dirty.Add(id);
            }
        }
        AsOf = batch.AsOf;
        return dirty;
    }

    private void ValidateOwnership(SourceBatch batch)
    {
        var childClaims = new Dictionary<string, string>(StringComparer.Ordinal);
        var scheduleClaims = new Dictionary<string, string>(StringComparer.Ordinal);
        foreach (var p in batch.Targets)
            if (string.IsNullOrWhiteSpace(p.TargetId) || p.Quantity <= 0)
                throw new InvalidDataException("Target identity and quantity must be valid.");
        foreach (var s in batch.Schedules)
        {
            if (s.ExpectedQuantity < 0) throw new InvalidDataException("Negative planned quantity.");
            Claim(s.ScheduleId, s.TargetId, _scheduleOwners, scheduleClaims);
        }
        foreach (var w in batch.WorkOrders)
        {
            if (w.Quantity <= 0) throw new InvalidDataException("Nonpositive child quantity.");
            Claim(w.WorkOrderId, w.TargetId, _childOwners, childClaims);
            Claim(w.ScheduleId, w.TargetId, _scheduleOwners, scheduleClaims);
        }
        foreach (var m in batch.Metadata)
            if (string.IsNullOrWhiteSpace(m.TargetId)) throw new InvalidDataException("Missing target identity.");
    }

    private static void Claim(string id, string owner, Dictionary<string, string> existing,
        Dictionary<string, string> pending)
    {
        if (string.IsNullOrWhiteSpace(id) || string.IsNullOrWhiteSpace(owner) ||
            existing.TryGetValue(id, out var old) && old != owner ||
            pending.TryGetValue(id, out var other) && other != owner)
            throw new InvalidDataException("Conflicting or missing observation ownership.");
        pending[id] = owner;
    }
}
