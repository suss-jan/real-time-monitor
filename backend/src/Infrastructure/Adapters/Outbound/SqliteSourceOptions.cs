namespace Monitoring.Infrastructure.Adapters.Outbound;

public sealed class SqliteSourceOptions
{
    public string DatabasePath { get; set; } = "demo.db";
    public int CommandTimeoutSeconds { get; set; } = 1;
}
