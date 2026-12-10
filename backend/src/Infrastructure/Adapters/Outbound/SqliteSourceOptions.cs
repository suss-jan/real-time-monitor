namespace Monitoring.Infrastructure.Adapters.Outbound;

public sealed class SqliteSourceOptions
{
    public string DatabasePath { get; set; } = "demo.db";
    // The simulator advances its source clock faster than wall time.
    public int LookbackSourceSeconds { get; set; } = 180;
    public int CommandTimeoutSeconds { get; set; } = 1;
}
