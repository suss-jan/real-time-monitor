using System.Globalization;
using AlgoMonitor.Domain;

namespace AlgoMonitor.Api;

public sealed record OrderRow(
    int ServerId,
    int TargetId,
    DateOnly TradingDate,
    string SourceTime,
    string State)
{
    public static OrderRow From(TargetState item) =>
        new(item.Key.ServerId, item.Key.TargetId,
            item.TradingDate, item.SourceTime.ToString("HH:mm:ss.fff", CultureInfo.InvariantCulture), item.State);
}
