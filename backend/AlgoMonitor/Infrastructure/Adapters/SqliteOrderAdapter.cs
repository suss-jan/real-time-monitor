using AlgoMonitor.Domain;
using AlgoMonitor.Application.Ports;
using Microsoft.Data.Sqlite;
using System.Globalization;
namespace AlgoMonitor.Infrastructure.Adapters;

public sealed class SqliteOrderAdapter(SqliteConnection connection) : IOrderSource
{
    public async Task<SourceBatch<TargetState>> GetTargetStatesAsync(SourceCursor? cursor, CancellationToken cancellationToken)
    {
        long last = 0;
        if (cursor != null && (!long.TryParse(cursor.Value, NumberStyles.None, CultureInfo.InvariantCulture, out last) || last <= 0))
            throw new ArgumentException("Invalid SQLite cursor", nameof(cursor));
        using var cmd = connection.CreateCommand();
        cmd.CommandText = "SELECT seq,date,time,id_server,id_target,state FROM target_state WHERE seq > $last ORDER BY seq";
        cmd.Parameters.AddWithValue("$last", last);
        using var reader = await cmd.ExecuteReaderAsync(cancellationToken);
        var rows = new List<TargetState>();
        while (await reader.ReadAsync(cancellationToken))
        {
            last = reader.GetInt64(0);
            rows.Add(new(new(reader.GetInt32(3), reader.GetInt32(4)),
                DateOnly.ParseExact(reader.GetString(1), "yyyy-MM-dd", CultureInfo.InvariantCulture),
                TimeOnly.FromTimeSpan(TimeSpan.FromMilliseconds(reader.GetInt32(2))),
                reader.IsDBNull(5) ? "" : reader.GetString(5)));
        }
        return new(rows, rows.Count == 0 ? cursor : new(last.ToString(CultureInfo.InvariantCulture)));
    }
}
