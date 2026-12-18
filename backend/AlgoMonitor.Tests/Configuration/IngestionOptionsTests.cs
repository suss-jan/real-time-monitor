using AlgoMonitor.Configuration;
using Microsoft.Extensions.Configuration;
using Xunit;

namespace AlgoMonitor.Tests.Configuration;

public class IngestionOptionsTests
{
    [Fact]
    public void BindsBothSections()
    {
        var config = new ConfigurationManager();
        config["Ingestion:Polling:IntervalMs"] = "250";
        config["Ingestion:Reconciliation:DailyTimes:0"] = "05:00:00";

        var options = config.GetRequiredSection("Ingestion").Get<IngestionOptions>()!;
        Assert.Equal(250, options.Polling.IntervalMs);
        Assert.Equal("05:00:00", Assert.Single(options.Reconciliation.DailyTimes));
    }

    [Fact]
    public void DefaultsToPollingOnly()
    {
        var options = new IngestionOptions();
        Assert.Equal(500, options.Polling.IntervalMs);
        Assert.Empty(options.Reconciliation.DailyTimes);
        Assert.Throws<ArgumentOutOfRangeException>(() => options.Polling.IntervalMs = -1);
    }
}
