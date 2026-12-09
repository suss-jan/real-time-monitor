using Monitoring.Domain.Entities;

namespace Monitoring.Domain.Monitoring;

/// <summary>Observed facts for one parent; this entity does not execute or amend orders.</summary>
public sealed class MonitoredTarget(string targetId)
{
    private readonly Dictionary<string, SchedulePoint> _schedules = new(StringComparer.Ordinal);
    private readonly Dictionary<string, WorkOrder> _workOrders = new(StringComparer.Ordinal);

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
        _schedules[point.ScheduleId] = point;
        return true;
    }

    internal bool Observe(WorkOrder order)
    {
        EnsureOwner(order.TargetId);
        if (_workOrders.TryGetValue(order.WorkOrderId, out var old) && old == order) return false;
        _workOrders[order.WorkOrderId] = order;
        return true;
    }

    public long ExpectedQuantityAt(DateTimeOffset asOf) =>
        _schedules.Values.Where(s => s.ExpectedAt <= asOf).Sum(s => s.ExpectedQuantity);

    public long GeneratedQuantityAt(DateTimeOffset asOf) =>
        _workOrders.Values.Where(w => w.GeneratedAt <= asOf).Sum(w => w.Quantity);

    private void EnsureOwner(string owner)
    {
        if (!StringComparer.Ordinal.Equals(TargetId, owner))
            throw new InvalidDataException("Observation belongs to a different target.");
    }
}
