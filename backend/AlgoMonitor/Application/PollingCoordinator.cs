using AlgoMonitor.Application.Ports;

namespace AlgoMonitor.Application;

/// <summary>Single writer for the fictional order feed.</summary>
public sealed class PollingCoordinator(IOrderSource orderSource, OrderStore orderStore)
{
    private SourceCursor? checkpoint;

    public Task PollOnceAsync(CancellationToken cancellationToken) =>
        ReadAsync(false, cancellationToken);

    public Task ReconcileAsync(CancellationToken cancellationToken) =>
        ReadAsync(true, cancellationToken);

    private async Task ReadAsync(bool fullSnapshot, CancellationToken token)
    {
        token.ThrowIfCancellationRequested();
        var result = await orderSource.GetTargetStatesAsync(fullSnapshot ? null : checkpoint, token);
        token.ThrowIfCancellationRequested();

        if (fullSnapshot)
            orderStore.Replace(result.Items);
        else
            orderStore.Apply(result.Items);

        checkpoint = result.NextCursor;
    }
}
