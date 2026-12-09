using Microsoft.Data.Sqlite;
using Monitoring.Infrastructure.Adapters.Outbound;
using Monitoring.Application.Interfaces.Outbound;
using Xunit;

namespace Monitoring.IntegrationTests;

public sealed class SqliteSourceTests
{
    [Fact]
    public void ReadsLateRowsWithOverlapAndDoesNotRegressCursor()
    {
        var path = Path.Combine(Path.GetTempPath(), Guid.NewGuid() + ".db");
        try
        {
            using var writer = new SqliteConnection($"Data Source={path};Pooling=False");
            writer.Open();
            using var command = writer.CreateCommand();
            command.CommandText = "PRAGMA journal_mode=WAL";
            command.ExecuteNonQuery();
            command.CommandText = File.ReadAllText(Path.Combine(AppContext.BaseDirectory, "schema.sql"));
            command.ExecuteNonQuery();
            command.CommandText = """
                INSERT INTO source_clock VALUES ('demo','2030-01-02T10:00:05.000Z',0);
                INSERT INTO target VALUES ('DEMO-T','FICTION-A','HK','VWAP','Buy',1000,'2030-01-02T09:30:00.000Z');
                INSERT INTO expected_schedule VALUES ('DEMO-S','DEMO-T','2030-01-02T10:00:00.000Z',500);
                INSERT INTO work_order VALUES ('DEMO-W2','DEMO-T','DEMO-S',250,20,'New',
                    '2030-01-02T10:00:04.000Z','2030-01-02T10:00:05.000Z');
                """;
            command.ExecuteNonQuery();
            using var source = new SqliteSource(path, TimeSpan.FromSeconds(10));
            var first = source.Read(new(null, null, null, null));
            Assert.Single(first.Batch.WorkOrders);
            command.CommandText = """
                INSERT INTO work_order VALUES ('DEMO-W1','DEMO-T','DEMO-S',250,20,'New',
                    '2030-01-02T10:00:01.000Z','2030-01-02T10:00:07.000Z');
                UPDATE source_clock SET as_of='2030-01-02T10:00:07.000Z';
                """;
            command.ExecuteNonQuery();
            var second = source.Read(first.NextCursor);
            Assert.Equal(2, second.Batch.WorkOrders.Count);
            Assert.Equal(first.NextCursor.WorkOrderTime, second.NextCursor.WorkOrderTime);
            Assert.Contains(second.Batch.WorkOrders, w => w.WorkOrderId == "DEMO-W1");

            // A record delayed beyond the overlap is recoverable by full reconciliation.
            command.CommandText = """
                INSERT INTO work_order VALUES ('DEMO-W0','DEMO-T','DEMO-S',50,20,'New',
                    '2030-01-02T09:59:00.000Z','2030-01-02T10:00:08.000Z');
                UPDATE source_clock SET as_of='2030-01-02T10:00:08.000Z';
                """;
            command.ExecuteNonQuery();
            Assert.DoesNotContain(source.Read(second.NextCursor).Batch.WorkOrders, w => w.WorkOrderId == "DEMO-W0");
            Assert.Contains(source.Read(second.NextCursor, reconcile: true).Batch.WorkOrders, w => w.WorkOrderId == "DEMO-W0");
        }
        finally
        {
            foreach (var suffix in new[] { "", "-wal", "-shm" })
                if (File.Exists(path + suffix)) File.Delete(path + suffix);
        }
    }
}
