using Microsoft.AspNetCore.SignalR;
using Monitoring.Application.DTOs;
using Monitoring.Application.Interfaces.Outbound;

namespace Monitoring.Infrastructure.Adapters.Outbound;

public sealed class SignalRPublisher(IHubContext<MonitoringHub> hub) : IUpdatePublisher
{
    public Task PublishAsync(DeltaBatch delta, CancellationToken cancellationToken) =>
        hub.Clients.All.SendAsync("MonitoringDelta", delta, cancellationToken);
}
