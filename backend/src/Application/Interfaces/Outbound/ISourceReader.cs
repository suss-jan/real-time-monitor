using Monitoring.Domain.Entities;

namespace Monitoring.Application.Interfaces.Outbound;

// Cursor is application-level ingestion bookkeeping, not trading state.
public sealed record SourceCursor(string? SessionId, DateTimeOffset? TargetTime,
    DateTimeOffset? WorkOrderTime, DateTimeOffset? PriceTime, DateTimeOffset? LastAsOf = null);
public sealed record SourceRead(SourceBatch Batch, SourceCursor NextCursor);

public interface ISourceReader
{
    SourceRead Read(SourceCursor cursor, bool reconcile = false);
}

public sealed class SourceUnavailableException(string message, Exception inner) : IOException(message, inner) { }
