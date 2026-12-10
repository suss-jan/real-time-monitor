using Monitoring.Domain.Entities;

namespace Monitoring.Application.Interfaces.Outbound;

// Cursor is application-level ingestion bookkeeping, not trading state.
// Numeric append positions for the synthetic adapter; other sources require verified cursor semantics.
public sealed record SourceOffsets(long Target = 0, long Schedule = 0, long Metadata = 0, long WorkOrder = 0, long Quote = 0);
public sealed record SourceCursor(string? SessionId, DateTimeOffset? TargetTime,
    DateTimeOffset? WorkOrderTime, DateTimeOffset? PriceTime, DateTimeOffset? LastAsOf = null, SourceOffsets? Offsets = null);
public sealed record SourceRead(SourceBatch Batch, SourceCursor NextCursor, bool FullRead = false);

public interface ISourceReader
{
    SourceRead Read(SourceCursor cursor, bool reconcile = false);
}

public sealed class SourceUnavailableException(string message, Exception inner) : IOException(message, inner) { }
