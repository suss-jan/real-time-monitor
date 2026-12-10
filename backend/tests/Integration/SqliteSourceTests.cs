using Microsoft.Data.Sqlite;
using Monitoring.Infrastructure.Adapters.Outbound;
using Monitoring.Application.Interfaces.Outbound;
using Xunit;

namespace Monitoring.IntegrationTests;

public sealed class SqliteSourceTests
{
    [Fact]
    public void PollsOnlyNewFactsIncludingEqualTimestampAndVeryLateChildren()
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
            using var source = new SqliteSource(path);
            var first = source.Read(new(null, null, null, null));
            Assert.True(first.FullRead);
            Assert.Single(first.Batch.Targets);
            Assert.Single(first.Batch.Schedules);
            Assert.Single(first.Batch.WorkOrders);
            var idle = source.Read(first.NextCursor);
            Assert.False(idle.FullRead);
            Assert.Empty(idle.Batch.Targets);
            Assert.Empty(idle.Batch.Schedules);
            Assert.Empty(idle.Batch.WorkOrders);
            Assert.Empty(idle.Batch.Metadata);
            Assert.Empty(idle.Batch.Quotes);

            command.CommandText = """
                INSERT INTO target VALUES ('DEMO-T2','FICTION-B','HK','TWAP','Sell',1000,'2030-01-02T09:30:00.000Z');
                INSERT INTO expected_schedule VALUES ('DEMO-S2','DEMO-T2','2030-01-02T10:00:00.000Z',1000);
                INSERT INTO work_order VALUES ('DEMO-W1','DEMO-T','DEMO-S',250,20,'New',
                    '2030-01-02T09:50:00.000Z','2030-01-02T10:00:05.000Z');
                """;
            command.ExecuteNonQuery();
            // Equal source clock and equal visibility timestamp: no data may be skipped.
            var second = source.Read(first.NextCursor);
            Assert.Equal("DEMO-T2", Assert.Single(second.Batch.Targets).TargetId);
            Assert.Equal("DEMO-S2", Assert.Single(second.Batch.Schedules).ScheduleId);
            Assert.Equal("DEMO-W1", Assert.Single(second.Batch.WorkOrders).WorkOrderId);
            Assert.Equal(first.NextCursor.WorkOrderTime, second.NextCursor.WorkOrderTime);
            // The adapter must not consume a cursor until the application accepts it.
            Assert.Equal(second.Batch.WorkOrders.ToArray(), source.Read(first.NextCursor).Batch.WorkOrders.ToArray());
            Assert.Empty(source.Read(second.NextCursor).Batch.WorkOrders);
            // Existing-ID corrections are recovered by deliberate reconciliation.
            command.CommandText = "UPDATE work_order SET quantity=300 WHERE workorder_id='DEMO-W1'";
            command.ExecuteNonQuery();
            var corrected = source.Read(second.NextCursor, reconcile: true);
            Assert.True(corrected.FullRead);
            Assert.Equal(2, corrected.Batch.Targets.Count);
            Assert.Equal(2, corrected.Batch.Schedules.Count);
            Assert.Contains(corrected.Batch.WorkOrders, w => w.WorkOrderId == "DEMO-W1" && w.Quantity == 300);
            Assert.Empty(source.Read(corrected.NextCursor).Batch.WorkOrders);
        }
        finally
        {
            foreach (var suffix in new[] { "", "-wal", "-shm" })
                if (File.Exists(path + suffix)) File.Delete(path + suffix);
        }
    }
}
