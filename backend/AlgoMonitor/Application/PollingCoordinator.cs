using AlgoMonitor.Application.Ports;

namespace AlgoMonitor.Application;

/// <summary>Single writer for the fictional order feed.</summary>
public sealed class PollingCoordinator(IOrderSource orderSource, OrderStore orderStore)
{
    private SourceCursor? checkpoint;

    public Task<OrderUpdate?> PollOnceAsync(CancellationToken cancellationToken) =>
        ReadAsync(false, cancellationToken);

    public Task<OrderUpdate?> ReconcileAsync(CancellationToken cancellationToken) =>
        ReadAsync(true, cancellationToken);

    private async Task<OrderUpdate?> ReadAsync(bool fullSnapshot, CancellationToken token)
    {
        token.ThrowIfCancellationRequested();
        var result = await orderSource.GetTargetStatesAsync(fullSnapshot ? null : checkpoint, token);
        token.ThrowIfCancellationRequested();

        IReadOnlyList<TargetStateChange> changes = [];
        if (fullSnapshot)
            orderStore.Replace(result.Items);
        else
            changes = orderStore.Apply(result.Items);

        checkpoint = result.NextCursor;
        if (!fullSnapshot && changes.Count == 0) return null;
        return new(orderStore.InstanceId, orderStore.Version, fullSnapshot, changes);
    }
}

public sealed record OrderUpdate(Guid InstanceId, long Version, bool IsReset,
    IReadOnlyList<TargetStateChange> Changes);
