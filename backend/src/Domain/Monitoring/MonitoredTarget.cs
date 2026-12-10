using Monitoring.Domain.Entities;

namespace Monitoring.Domain.Monitoring;

/// <summary>Observed facts for one parent; this entity does not execute or amend orders.</summary>
public sealed class MonitoredTarget(string targetId)
{
    private readonly Dictionary<string, SchedulePoint> _schedules = new(StringComparer.Ordinal);
    private readonly Dictionary<string, WorkOrder> _workOrders = new(StringComparer.Ordinal);

    private readonly SortedDictionary<DateTimeOffset, long> _pendingExpected = new();
    private readonly SortedDictionary<DateTimeOffset, long> _pendingGenerated = new();
    private DateTimeOffset? _asOf;
    private long _expected;
    private long _generated;
    public long DetailVersion { get; private set; }

    public string TargetId { get; } = targetId;
    public ParentOrder? Parent { get; private set; }
    public OrderMetadata? Metadata { get; private set; }
    public IReadOnlyCollection<SchedulePoint> Schedules => _schedules.Values;
    public IReadOnlyCollection<WorkOrder> WorkOrders => _workOrders.Values;
    public bool IsTerminal => Metadata?.ParentStatus is "Filled" or "Cancelled" or "Rejected" or "Expired";

    internal bool Observe(ParentOrder parent)
    {
        EnsureOwner(parent.TargetId);
        if (Parent == parent) return false;
        Parent = parent;
        return true;
    }

    internal bool Observe(OrderMetadata metadata)
    {
        EnsureOwner(metadata.TargetId);
        if (Metadata == metadata) return false;
        Metadata = metadata;
        return true;
    }

    internal bool Observe(SchedulePoint point)
    {
        EnsureOwner(point.TargetId);
        if (_schedules.TryGetValue(point.ScheduleId, out var old) && old == point) return false;
        if (old is not null) Adjust(_pendingExpected, ref _expected, old.ExpectedAt, -old.ExpectedQuantity);
        Adjust(_pendingExpected, ref _expected, point.ExpectedAt, point.ExpectedQuantity);
        _schedules[point.ScheduleId] = point;
        DetailVersion++;
        return true;
    }

    internal bool Observe(WorkOrder order)
    {
        EnsureOwner(order.TargetId);
        if (_workOrders.TryGetValue(order.WorkOrderId, out var old) && old == order) return false;
        if (old is not null) Adjust(_pendingGenerated, ref _generated, old.GeneratedAt, -old.Quantity);
        Adjust(_pendingGenerated, ref _generated, order.GeneratedAt, order.Quantity);
        _workOrders[order.WorkOrderId] = order;
        DetailVersion++;
        return true;
    }

    // Current-clock queries use running totals. Historical/ad hoc queries retain their
    // original semantics by falling back to the authoritative observed records.
    public long ExpectedQuantityAt(DateTimeOffset asOf) => _asOf == asOf ? _expected :
        _schedules.Values.Where(s => s.ExpectedAt <= asOf).Sum(s => s.ExpectedQuantity);

    public long GeneratedQuantityAt(DateTimeOffset asOf) => _asOf == asOf ? _generated :
        _workOrders.Values.Where(w => w.GeneratedAt <= asOf).Sum(w => w.Quantity);

    internal bool AdvanceTo(DateTimeOffset asOf)
    {
        if (_asOf is { } previous && asOf < previous)
            throw new InvalidDataException("Target clock regressed.");
        var expected = _expected;
        var generated = _generated;
        Drain(_pendingExpected, ref _expected, asOf);
        Drain(_pendingGenerated, ref _generated, asOf);
        _asOf = asOf;
        return expected != _expected || generated != _generated;
    }

    private void Adjust(SortedDictionary<DateTimeOffset, long> pending, ref long total,
        DateTimeOffset effectiveAt, long delta)
    {
        if (_asOf is { } now && effectiveAt <= now)
            total = checked(total + delta);
        else
        {
            var next = checked(pending.GetValueOrDefault(effectiveAt) + delta);
            if (next == 0) pending.Remove(effectiveAt);
            else pending[effectiveAt] = next;
        }
    }

    private static void Drain(SortedDictionary<DateTimeOffset, long> pending, ref long total, DateTimeOffset asOf)
    {
        while (pending.Count > 0)
        {
            var first = pending.First();
            if (first.Key > asOf) break;
            total = checked(total + first.Value);
            pending.Remove(first.Key);
        }
    }

    private void EnsureOwner(string owner)
    {
        if (!StringComparer.Ordinal.Equals(TargetId, owner))
            throw new InvalidDataException("Observation belongs to a different target.");
    }
}
