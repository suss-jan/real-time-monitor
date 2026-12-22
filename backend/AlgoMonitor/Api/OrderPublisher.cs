using AlgoMonitor.Application;
using Microsoft.AspNetCore.SignalR;

namespace AlgoMonitor.Api;

public sealed class OrderPublisher(IHubContext<OrdersHub> hub, ILogger<OrderPublisher> logger)
{
    public async Task PublishAsync(OrderUpdate? update, CancellationToken token)
    {
        if (update is null) return;
        try
        {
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
            logger.LogWarning(ex, "Broadcast failed for order version {Version}", update.Version);
        }
    }
}
