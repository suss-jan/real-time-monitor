using System.Text.Json;
using AlgoMonitor.Api;
using AlgoMonitor.Domain;
using Xunit;

namespace AlgoMonitor.Tests.Api;

public class OrderRowTests
{
    [Theory]
    [InlineData("Working")]
    [InlineData("")]
    public void SerializesBlotterFields(string state)
    {
        var item = new TargetState(new TargetKey(1, 1001),
            new DateOnly(2026, 12, 16), new TimeOnly(9, 30, 0, 500), state);

        var row = OrderRow.From(item);
        var json = JsonSerializer.SerializeToElement(row, JsonSerializerOptions.Web);

        Assert.Equal(1, json.GetProperty("serverId").GetInt32());
        Assert.Equal(1001, json.GetProperty("targetId").GetInt32());
        Assert.Equal("2026-12-16", json.GetProperty("tradingDate").GetString());
        Assert.Equal("09:30:00.500", json.GetProperty("sourceTime").GetString());
        Assert.Equal(state, json.GetProperty("state").GetString());
    }
}
