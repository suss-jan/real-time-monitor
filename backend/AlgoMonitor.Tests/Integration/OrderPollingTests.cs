using AlgoMonitor.Domain;
using AlgoMonitor.Application;
using AlgoMonitor.Infrastructure.Adapters;
using Microsoft.Data.Sqlite;
using Xunit;

namespace AlgoMonitor.Tests.Integration;

public class OrderPollingTests
{
    [Fact]
    public async Task PollingKeepsLatestStateAcrossBatches()
    {
        using var db = new SqliteConnection("Data Source=:memory:");
        db.Open();
        using var sql = db.CreateCommand();
        sql.CommandText = """
            CREATE TABLE target_state (
                seq INTEGER PRIMARY KEY, date TEXT NOT NULL, time INTEGER NOT NULL,
                id_server INTEGER NOT NULL, id_target INTEGER NOT NULL, state TEXT);
            INSERT INTO target_state VALUES
                (1,'2026-12-16',34200000,1,1001,'New'),
                (2,'2026-12-16',34201000,1,1002,'Working');
            """;
        sql.ExecuteNonQuery();

        var store = new OrderStore();
        var coordinator = new PollingCoordinator(new SqliteOrderAdapter(db), store);
        await coordinator.PollOnceAsync(CancellationToken.None);
        var key = new TargetKey(1, 1001);
        var other = new TargetKey(1, 1002);
        Assert.Equal("New", store.GetTargetState(key)?.State);
        Assert.Equal("Working", store.GetTargetState(other)?.State);
        Assert.Equal(2, store.TargetStateCount);

        sql.CommandText = """
            INSERT INTO target_state VALUES (3,'2026-12-16',34202000,1,1001,'Filled');
            """;
        sql.ExecuteNonQuery();
        await coordinator.PollOnceAsync(CancellationToken.None);
        await coordinator.PollOnceAsync(CancellationToken.None);

        Assert.Equal("Filled", store.GetTargetState(key)?.State);
        Assert.Equal("Working", store.GetTargetState(other)?.State);
        Assert.Equal(2, store.TargetStateCount);
    }
}
