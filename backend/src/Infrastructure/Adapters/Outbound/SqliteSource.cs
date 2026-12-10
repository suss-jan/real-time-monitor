using System.Globalization;
using Microsoft.Data.Sqlite;
using Monitoring.Domain.Entities;
using Monitoring.Application.Interfaces.Outbound;

namespace Monitoring.Infrastructure.Adapters.Outbound;

/// <summary>Read-only adapter for the independent simulator v2 schema.</summary>
public sealed class SqliteSource : ISourceReader, IDisposable
{
    private readonly string _connectionString;
    private SqliteConnection? _connection;

    public SqliteSource(string databasePath, int timeoutSeconds = 1)
    {
        _connectionString = new SqliteConnectionStringBuilder
        {
            DataSource = databasePath, Mode = SqliteOpenMode.ReadOnly, DefaultTimeout = timeoutSeconds,
            Pooling = false,
        }.ToString();
    }

    public SourceRead Read(SourceCursor cursor, bool reconcile = false)
    {
        try
        {
            if (_connection is null)
            {
                _connection = new SqliteConnection(_connectionString);
                _connection.Open();
            }
            return ReadCore(cursor, reconcile);
        }
        catch (SqliteException ex)
        {
            Dispose();
            throw new SourceUnavailableException("SQLite source could not be read.", ex);
        }
    }

    private SourceRead ReadCore(SourceCursor cursor, bool reconcile)
    {
        using var tx = _connection!.BeginTransaction(deferred: true);
        var clocks = ReadRows(tx, "SELECT session_id, as_of FROM source_clock",
            r => (Session: r.GetString(0), AsOf: Parse(r.GetString(1))));
        if (clocks.Count != 1) throw new InvalidDataException("Expected one simulated session clock.");
        var clock = clocks[0];
        var reset = cursor.SessionId != clock.Session;
        var full = reset || reconcile || cursor.Offsets is null;
        var offset = full ? new SourceOffsets() : cursor.Offsets!;

        // Synthetic SQLite contract: positive rowids, append-only observations, no DELETE,
        // rowid reuse, VACUUM or replacement while running. Independent cursors avoid
        // event-time ties and late arrivals. Full reconciliation also sees in-place updates.
        var (targets, targetPosition) = ReadAfter(tx, """
            SELECT target_id, symbol, exchange, algo, side, qty, created_at, rowid
            FROM target WHERE rowid > $after ORDER BY rowid
            """, r => new ParentOrder(r.GetString(0), r.GetString(1), r.GetString(2), r.GetString(3),
                r.GetString(4), r.GetInt64(5), Parse(r.GetString(6))), offset.Target);
        var (schedules, schedulePosition) = ReadAfter(tx, """
            SELECT schedule_id, target_id, expected_at, expected_qty, rowid
            FROM expected_schedule WHERE rowid > $after ORDER BY rowid
            """, r => new SchedulePoint(r.GetString(0), r.GetString(1), Parse(r.GetString(2)), r.GetInt64(3)), offset.Schedule);
        var (metadata, metadataPosition) = ReadAfter(tx, """
            SELECT target_id, currency, reference_price, reference_at, client, account, flow_type,
                   order_type, limit_price, start_at, end_at, min_participation_pct,
                   max_participation_pct, target_participation_pct, parent_status, rowid
            FROM target_metadata WHERE rowid > $after ORDER BY rowid
            """, r => new OrderMetadata(r.GetString(0), r.GetString(1), r.GetDecimal(2),
                Parse(r.GetString(3)), r.GetString(4), r.GetString(5), r.GetString(6), r.GetString(7),
                r.IsDBNull(8) ? null : r.GetDecimal(8), Parse(r.GetString(9)), Parse(r.GetString(10)),
                NullableDouble(r, 11), NullableDouble(r, 12), NullableDouble(r, 13), r.GetString(14)), offset.Metadata);
        var (orders, orderPosition) = ReadAfter(tx, """
            SELECT workorder_id, target_id, schedule_id, quantity, price, status, generated_at, rowid
            FROM work_order WHERE rowid > $after ORDER BY rowid
            """, r => new WorkOrder(r.GetString(0), r.GetString(1), r.GetString(2), r.GetInt64(3),
                r.GetDecimal(4), r.GetString(5), Parse(r.GetString(6))), offset.WorkOrder);
        var (quotes, quotePosition) = ReadAfter(tx, """
            SELECT price_id, symbol, exchange, currency, observed_at, price, rowid
            FROM market_price WHERE rowid > $after ORDER BY rowid
            """, r => new MarketQuote(r.GetString(0), r.GetString(1), r.GetString(2), r.GetString(3),
                Parse(r.GetString(4)), r.GetDecimal(5)), offset.Quote);
        tx.Commit();

        // Return positions only; the caller advances them after successful application.
        // Event-time maxima remain diagnostics, never the incremental query predicate.
        var next = new SourceCursor(clock.Session,
            Max(reset ? null : cursor.TargetTime, targets.Select(t => t.CreatedAt)),
            Max(reset ? null : cursor.WorkOrderTime, orders.Select(w => w.GeneratedAt)),
            Max(reset ? null : cursor.PriceTime, quotes.Select(q => q.ObservedAt)), clock.AsOf,
            new SourceOffsets(targetPosition, schedulePosition, metadataPosition, orderPosition, quotePosition));
        return new(new SourceBatch(clock.Session, clock.AsOf, targets, schedules, orders, metadata, quotes), next, full);
    }

    private List<T> ReadRows<T>(SqliteTransaction tx, string sql, Func<SqliteDataReader, T> map)
    {
        using var command = _connection!.CreateCommand();
        command.Transaction = tx;
        command.CommandText = sql;
        using var reader = command.ExecuteReader();
        var records = new List<T>();
        while (reader.Read()) records.Add(map(reader));
        return records;
    }

    private (List<T> Rows, long Position) ReadAfter<T>(SqliteTransaction tx, string sql,
        Func<SqliteDataReader, T> map, long after)
    {
        using var command = _connection!.CreateCommand();
        command.Transaction = tx;
        command.CommandText = sql;
        command.Parameters.AddWithValue("$after", after);
        using var reader = command.ExecuteReader();
        var rows = new List<T>();
        var position = after;
        while (reader.Read())
        {
            rows.Add(map(reader));
            position = reader.GetInt64(reader.FieldCount - 1);
        }
        return (rows, position);
    }

    private static DateTimeOffset Parse(string value) => DateTimeOffset.Parse(value, CultureInfo.InvariantCulture,
        DateTimeStyles.AssumeUniversal | DateTimeStyles.AdjustToUniversal);
    private static double? NullableDouble(SqliteDataReader r, int ordinal) => r.IsDBNull(ordinal) ? null : r.GetDouble(ordinal);
    private static DateTimeOffset? Max(DateTimeOffset? old, IEnumerable<DateTimeOffset> values)
    {
        foreach (var value in values)
            if (old is null || value > old.Value) old = value;
        return old;
    }

    public void Dispose()
    {
        _connection?.Dispose();
        _connection = null;
    }
}
