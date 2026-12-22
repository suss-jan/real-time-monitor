using AlgoMonitor.Application;
using Microsoft.AspNetCore.SignalR;

namespace AlgoMonitor.Api;

public sealed class OrderPublisher(IHubContext<OrdersHub> hub, ILogger<OrderPublisher> logger,
    OrderStore store, TimeProvider clock)
{
    private static readonly TimeSpan HeartbeatInterval = TimeSpan.FromSeconds(5);
    private long? lastHeartbeat;

    public async Task PublishAsync(OrderUpdate? update, CancellationToken token)
    {

        try
        {
            // Confirm successful polling during quiet periods
            if (update is null)
            {
                var now = clock.GetTimestamp();
                if (lastHeartbeat is long previous &&
                    clock.GetElapsedTime(previous, now) < HeartbeatInterval)
                    return;

                // Send the current version without copying orders
                await hub.Clients.All.SendAsync("OrdersHeartbeat",
                    new { store.InstanceId, store.Version }, token);
                lastHeartbeat = now;
                return;
            }

            // Notify clients to reload the snapshot
            if (update.IsReset)
            {
                await hub.Clients.All.SendAsync("OrdersReset",
                    new { update.InstanceId, update.Version }, token);
                return;
            }

            // Map the current states to grid rows
            var orders = update.Changes.Select(c => OrderRow.From(c.Current)).ToArray();

            // Broadcast changed orders
            await hub.Clients.All.SendAsync("OrdersChanged",
                new { update.InstanceId, update.Version, orders }, token);
        }
        catch (Exception ex) when (!token.IsCancellationRequested)
        {
            // Log the delivery failure
            logger.LogWarning(ex, "Broadcast failed for order version {Version}", store.Version);
        }
    }
}
