namespace AlgoMonitor.Configuration;

public sealed class IngestionOptions
{
    public PollingOptions Polling { get; set; } = new();
    public ReconciliationOptions Reconciliation { get; set; } = new();
}

public sealed class PollingOptions
{
    private int interval = 500;
    public int IntervalMs
    {
        get => interval;
        set { ArgumentOutOfRangeException.ThrowIfNegative(value); interval = value; }
    }
}

public sealed class ReconciliationOptions
{
    public string TimeZone { get; set; } = "Asia/Hong_Kong";
    public string[] DailyTimes { get; set; } = [];
}
