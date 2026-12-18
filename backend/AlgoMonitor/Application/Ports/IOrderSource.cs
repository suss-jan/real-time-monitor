using AlgoMonitor.Domain;
namespace AlgoMonitor.Application.Ports;

public sealed record SourceCursor(string Value);
public sealed record SourceBatch<T>(IReadOnlyList<T> Items, SourceCursor? NextCursor);
public interface IOrderSource
{
    Task<SourceBatch<TargetState>> GetTargetStatesAsync(SourceCursor? cursor, CancellationToken cancellationToken);
}
