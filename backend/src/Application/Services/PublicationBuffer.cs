using System.Threading.Channels;
using Monitoring.Application.DTOs;

namespace Monitoring.Application.Services;

/// <summary>Bounded FIFO between one ingestion writer and one publication reader.
/// Never drops or coalesces deltas (including alert transitions). Saturation applies backpressure.</summary>
public sealed class PublicationBuffer
{
    private readonly Channel<DeltaBatch> _channel;

    public PublicationBuffer(int capacity)
    {
        if (capacity <= 0) throw new ArgumentOutOfRangeException(nameof(capacity));
        _channel = Channel.CreateBounded<DeltaBatch>(new BoundedChannelOptions(capacity)
        {
            SingleWriter = true,
            SingleReader = true,
            FullMode = BoundedChannelFullMode.Wait,
            AllowSynchronousContinuations = false,
        });
    }

    public int Count => _channel.Reader.Count;
    public ValueTask EnqueueAsync(DeltaBatch delta, CancellationToken cancellationToken = default) =>
        _channel.Writer.WriteAsync(delta, cancellationToken);
    public IAsyncEnumerable<DeltaBatch> ReadAllAsync(CancellationToken cancellationToken = default) =>
        _channel.Reader.ReadAllAsync(cancellationToken);
}
