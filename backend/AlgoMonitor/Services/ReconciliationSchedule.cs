using AlgoMonitor.Configuration;
using System.Globalization;

namespace AlgoMonitor.Services;

public sealed class ReconciliationSchedule
{
    private readonly TimeZoneInfo zone;
    private readonly TimeOnly[] times;
    private DateTime? next;

    public ReconciliationSchedule(ReconciliationOptions options, DateTimeOffset start)
    {
        zone = TimeZoneInfo.FindSystemTimeZoneById(options.TimeZone);
        times = options.DailyTimes.Select(t =>
            TimeOnly.ParseExact(t, "HH:mm:ss", CultureInfo.InvariantCulture)).Order().ToArray();
        MarkSuccessful(start);
    }

    private DateTime Local(DateTimeOffset now) => TimeZoneInfo.ConvertTime(now, zone).DateTime;

    public bool IsDue(DateTimeOffset now) => next.HasValue && Local(now) >= next.Value;

    public void MarkSuccessful(DateTimeOffset startedAt)
    {
        if (times.Length == 0) return;
        var local = Local(startedAt);
        next = times.Select(t => local.Date + t.ToTimeSpan())
            .FirstOrDefault(t => t > local, local.Date.AddDays(1) + times[0].ToTimeSpan());
    }
}
