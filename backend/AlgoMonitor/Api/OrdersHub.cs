using Microsoft.AspNetCore.SignalR;

namespace AlgoMonitor.Api;

public sealed class OrdersHub : Hub
{
    public const string Route = "/hubs/orders";
}
