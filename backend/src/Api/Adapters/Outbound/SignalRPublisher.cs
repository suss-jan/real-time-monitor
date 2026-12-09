using Microsoft.AspNetCore.SignalR;
using Monitoring.Api.Hubs;
using Monitoring.Application.DTOs;
using Monitoring.Application.Interfaces.Outbound;

namespace Monitoring.Api.Adapters.Outbound;

public sealed class SignalRPublisher(IHubContext<MonitoringHub> hub) : IUpdatePublisher
{
    public Task PublishAsync(DeltaBatch delta, CancellationToken cancellationToken) =>
        hub.Clients.All.SendAsync("MonitoringDelta", delta, cancellationToken);
}
