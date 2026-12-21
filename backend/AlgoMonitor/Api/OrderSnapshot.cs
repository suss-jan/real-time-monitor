using AlgoMonitor.Application;

namespace AlgoMonitor.Api;

public sealed record OrderSnapshot(Guid InstanceId, long Version, OrderRow[] Orders)
{
    public static OrderSnapshot From(OrderStore store)
    {
        var snapshot = store.GetSnapshot();
        return new(snapshot.InstanceId, snapshot.Version,
            snapshot.Orders.Select(OrderRow.From).ToArray());
    }
}
