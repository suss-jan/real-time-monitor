using System.Globalization;
using System.Text.Json;
using AlgoMonitor.Application.Ports;
using AlgoMonitor.Domain;
using KdbSharp;

namespace KdbPreview;

internal sealed class LocalQuery(int port)
{
    // KdbSharp uses plain IPC here. Only use a trusted, approved loopback listener.
    public async Task<string> ReadAsync(string query, CancellationToken token)
    {
        using var deadline = CancellationTokenSource.CreateLinkedTokenSource(token);
        deadline.CancelAfter(TimeSpan.FromSeconds(10));
        var client = new KdbConnection(new KdbConnectionOptions
        {
            Host = "127.0.0.1",
            Port = port,
            Username = Environment.GetEnvironmentVariable("KDB_USER") ?? "",
            Password = Environment.GetEnvironmentVariable("KDB_PASSWORD") ?? ""
        });
        try
        {
            await client.OpenAsync(deadline.Token);
            return await client.GetAsync<string>(query, null, deadline.Token)
                ?? throw new InvalidDataException("Empty IPC response.");
        }
        finally
        {
            client.Close();
        }
    }
}

internal sealed class KdbOrderSource(LocalQuery client) : IOrderSource
{
    private static readonly DateOnly Epoch = new(2000, 1, 1);

    public async Task<SourceBatch<TargetState>> GetTargetStatesAsync(
        SourceCursor? cursor, CancellationToken cancellationToken)
    {
        long offset = 0;
        if (cursor != null && !long.TryParse(cursor.Value, NumberStyles.None,
                CultureInfo.InvariantCulture, out offset))
            throw new ArgumentException("Invalid row offset.", nameof(cursor));

        // Only the validated row position varies. Ask q for one extra row to detect overflow.
        var start = offset.ToString(CultureInfo.InvariantCulture);
        var query = ".j.j select[10001] daynum:`int$date,ms:`int$time,id_server,id_target,state " +
                    "from target_state where i>=" + start;
        var json = await client.ReadAsync(query, cancellationToken);
        using var document = JsonDocument.Parse(json);
        var rows = document.RootElement;
        if (rows.GetArrayLength() > 10000)
            throw new InvalidDataException("Preview limit exceeded. Use a smaller test table.");

        var items = new List<TargetState>(rows.GetArrayLength());
        foreach (var row in rows.EnumerateArray())
        {
            var key = new TargetKey(row.GetProperty("id_server").GetInt32(),
                row.GetProperty("id_target").GetInt32());
            var ms = row.GetProperty("ms").GetInt32();
            if (key.ServerId <= 0 || key.TargetId <= 0 || ms is < 0 or >= 86400000)
                throw new InvalidDataException("Invalid KDB order key or clock.");
            var day = Epoch.AddDays(row.GetProperty("daynum").GetInt32());
            var state = row.GetProperty("state").GetString() ?? "";
            items.Add(new(key, day, TimeOnly.FromTimeSpan(TimeSpan.FromMilliseconds(ms)), state));
        }

        // Only valid for an append-only, stable, unkeyed table within one session.
        var next = checked(offset + items.Count);
        return new(items, new SourceCursor(next.ToString(CultureInfo.InvariantCulture)));
    }
}
