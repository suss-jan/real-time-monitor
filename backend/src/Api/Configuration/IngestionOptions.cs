namespace Monitoring.Api.Configuration;

public sealed class IngestionOptions
{
    public int PollIntervalMs { get; set; } = 100;
    public int ReconciliationIntervalSeconds { get; set; } = 30;
}
