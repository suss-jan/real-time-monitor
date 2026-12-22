using AlgoMonitor.Application;
using AlgoMonitor.Domain;
using AlgoMonitor.Infrastructure.Adapters;
using Microsoft.Data.Sqlite;

namespace AlgoMonitor.Tests.Infrastructure.Adapters;

public sealed class StudioContractTests
{
    [Fact]
    public async Task ExtraSimulatorColumnsPreserveIncrementalReadsAndCorrections()
    {
        using var database = new SqliteConnection("Data Source=:memory:");
        await database.OpenAsync();
        using var command = database.CreateCommand();
        command.CommandText = """
            CREATE TABLE target_state (
                seq INTEGER PRIMARY KEY, date TEXT, time INTEGER,
                id_server INTEGER, id_target INTEGER, state TEXT, make INTEGER, leave INTEGER);
            INSERT INTO target_state VALUES(NULL,'2026-01-05',34200000,1,1001,'Filled',100,0);
            """;
        await command.ExecuteNonQueryAsync();

        var source = new SqliteOrderAdapter(database);
        var store = new OrderStore();
        var first = await source.GetTargetStatesAsync(null, CancellationToken.None);
        store.Apply(first.Items);

        // A correction after a fill must update the same row, even with extra columns.
        command.CommandText = """
            INSERT INTO target_state VALUES(NULL,'2026-01-05',34200001,1,1001,'Working',50,50);
            """;
        await command.ExecuteNonQueryAsync();
        var next = await source.GetTargetStatesAsync(first.NextCursor, CancellationToken.None);
        Assert.Single(next.Items);
        var change = Assert.Single(store.Apply(next.Items));
        Assert.Equal("Filled", change.Previous?.State);
        Assert.Equal("Working", store.GetTargetState(new TargetKey(1, 1001))?.State);
        Assert.Equal(1, store.TargetStateCount);
    }
}
