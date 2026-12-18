using AlgoMonitor.Configuration;
using AlgoMonitor.Services;
using Xunit;

namespace AlgoMonitor.Tests.Services;

public class ReconciliationScheduleTests
{
    // 04:59:59 HKT on December 17.
    private static readonly DateTimeOffset Start = new(2026, 12, 16, 20, 59, 59, TimeSpan.Zero);

    [Fact]
    public void MissedTimeStaysDueUntilSuccess()
    {
        var schedule = new ReconciliationSchedule(new() { DailyTimes = ["05:00:00"] }, Start);
        Assert.False(schedule.IsDue(Start));
        Assert.True(schedule.IsDue(Start.AddSeconds(1)));
        Assert.True(schedule.IsDue(Start.AddSeconds(20)));
        schedule.MarkSuccessful(Start.AddSeconds(20));
        Assert.False(schedule.IsDue(Start.AddMinutes(1)));
        Assert.True(schedule.IsDue(Start.AddDays(1).AddSeconds(1)));
    }

    [Fact]
    public void StartupCoversEarlierSlotsAndEmptyListDisablesSchedule()
    {
        var schedule = new ReconciliationSchedule(new() { DailyTimes = ["06:00:00", "05:00:00"] }, Start.AddMinutes(1));
        Assert.False(schedule.IsDue(Start.AddMinutes(2)));
        Assert.True(schedule.IsDue(Start.AddMinutes(62)));
        Assert.False(new ReconciliationSchedule(new(), Start).IsDue(Start.AddDays(10)));
    }

    [Fact]
    public void RejectsInvalidTime() =>
        Assert.Throws<FormatException>(() =>
            new ReconciliationSchedule(new() { DailyTimes = ["25:00:00"] }, Start));
}
