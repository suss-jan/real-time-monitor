namespace Monitoring.Api.Configuration;

public sealed class IngestionOptions
{
    public string DatabasePath { get; set; } = "";
    public int PollIntervalMs { get; set; } = 100;
    // The simulator advances its source clock faster than wall time.
    public int LookbackSourceSeconds { get; set; } = 180;
    public int ReconciliationIntervalSeconds { get; set; } = 30;
    public int CommandTimeoutSeconds { get; set; } = 1;
}
