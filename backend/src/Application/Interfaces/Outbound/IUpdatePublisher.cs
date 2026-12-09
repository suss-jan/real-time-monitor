using Monitoring.Application.DTOs;

namespace Monitoring.Application.Interfaces.Outbound;

public interface IUpdatePublisher
{
    Task PublishAsync(DeltaBatch delta, CancellationToken cancellationToken);
}
