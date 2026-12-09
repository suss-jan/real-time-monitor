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
    private readonly TimeSpan _overlap;

    public SqliteSource(string databasePath, TimeSpan overlap, int timeoutSeconds = 1)
    {
        if (overlap < TimeSpan.Zero) throw new ArgumentOutOfRangeException(nameof(overlap));
        _overlap = overlap;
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
        var full = reset || reconcile;

        var targets = ReadRows(tx, """
            SELECT target_id, symbol, exchange, algo, side, qty, created_at
            FROM target WHERE created_at >= $from ORDER BY created_at, target_id
            """, r => new ParentOrder(r.GetString(0), r.GetString(1), r.GetString(2), r.GetString(3),
                r.GetString(4), r.GetInt64(5), Parse(r.GetString(6))), LowerBound(full ? null : (cursor.LastAsOf ?? cursor.TargetTime)));

        // Expected time is an effective time, not an insertion cursor. The simulator
        // inserts complete schedules alongside parents; reconcile metadata/schedules periodically.
        var refreshStatic = full || targets.Count > 0;
        var schedules = refreshStatic ? ReadRows(tx, """
            SELECT schedule_id, target_id, expected_at, expected_qty FROM expected_schedule
            """, r => new SchedulePoint(r.GetString(0), r.GetString(1), Parse(r.GetString(2)), r.GetInt64(3))) : new List<SchedulePoint>();
        var metadata = refreshStatic ? ReadRows(tx, """
            SELECT target_id, currency, reference_price, reference_at, client, account, flow_type,
                   order_type, limit_price, start_at, end_at, min_participation_pct,
                   max_participation_pct, target_participation_pct, parent_status FROM target_metadata
            """, r => new OrderMetadata(r.GetString(0), r.GetString(1), r.GetDecimal(2),
                Parse(r.GetString(3)), r.GetString(4), r.GetString(5), r.GetString(6), r.GetString(7),
                r.IsDBNull(8) ? null : r.GetDecimal(8), Parse(r.GetString(9)), Parse(r.GetString(10)),
                NullableDouble(r, 11), NullableDouble(r, 12), NullableDouble(r, 13), r.GetString(14))) : new List<OrderMetadata>();

        var orders = ReadRows(tx, """
            SELECT workorder_id, target_id, schedule_id, quantity, price, status, generated_at
            FROM work_order WHERE generated_at >= $from ORDER BY generated_at, workorder_id
            """, r => new WorkOrder(r.GetString(0), r.GetString(1), r.GetString(2), r.GetInt64(3),
                r.GetDecimal(4), r.GetString(5), Parse(r.GetString(6))), LowerBound(full ? null : (cursor.LastAsOf ?? cursor.WorkOrderTime)));
        var quotes = ReadRows(tx, """
            SELECT price_id, symbol, exchange, currency, observed_at, price
            FROM market_price WHERE observed_at >= $from ORDER BY observed_at, price_id
            """, r => new MarketQuote(r.GetString(0), r.GetString(1), r.GetString(2), r.GetString(3),
                Parse(r.GetString(4)), r.GetDecimal(5)), LowerBound(full ? null : (cursor.LastAsOf ?? cursor.PriceTime)));
        tx.Commit();

        // The simulator commits its visibility clock with its data. Advance the query horizon
        // only after application succeeds; overlap and reconciliation recover late facts.
        // Keep observed-time maxima for diagnostics, not as the idle query horizon.
        var next = new SourceCursor(clock.Session,
            Max(reset ? null : cursor.TargetTime, targets.Select(t => t.CreatedAt)),
            Max(reset ? null : cursor.WorkOrderTime, orders.Select(w => w.GeneratedAt)),
            Max(reset ? null : cursor.PriceTime, quotes.Select(q => q.ObservedAt)), clock.AsOf);
        return new(new SourceBatch(clock.Session, clock.AsOf, targets, schedules, orders, metadata, quotes), next);
    }

    private List<T> ReadRows<T>(SqliteTransaction tx, string sql, Func<SqliteDataReader, T> map, string? from = null)
    {
        using var command = _connection!.CreateCommand();
        command.Transaction = tx;
        command.CommandText = sql;
        if (from is not null) command.Parameters.AddWithValue("$from", from);
        using var reader = command.ExecuteReader();
        var records = new List<T>();
        while (reader.Read()) records.Add(map(reader));
        return records;
    }

    private string LowerBound(DateTimeOffset? cursor) =>
        cursor is { } t ? t.Subtract(_overlap).UtcDateTime.ToString("yyyy-MM-ddTHH:mm:ss.fff'Z'", CultureInfo.InvariantCulture) : "";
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
