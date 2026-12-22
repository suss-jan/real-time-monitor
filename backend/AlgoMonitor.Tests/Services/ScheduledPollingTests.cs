using AlgoMonitor.Api;
using Microsoft.Extensions.DependencyInjection;
using AlgoMonitor.Configuration;
using AlgoMonitor.Application;
using AlgoMonitor.Application.Ports;
using AlgoMonitor.Domain;
using AlgoMonitor.Services;
using Microsoft.Extensions.Logging.Abstractions;
using Microsoft.Extensions.Options;
using Microsoft.Extensions.Time.Testing;
using System.Threading.Channels;
using Xunit;

namespace AlgoMonitor.Tests.Services;

public class ScheduledPollingTests
{
    private sealed class Source : IOrderSource
    {
        public readonly Channel<SourceCursor?> Calls = Channel.CreateUnbounded<SourceCursor?>();
        private int count;
        public Task<SourceBatch<TargetState>> GetTargetStatesAsync(SourceCursor? cursor, CancellationToken cancellationToken)
        {
            Calls.Writer.TryWrite(cursor);
            if (++count == 2) throw new TimeoutException();
            return Task.FromResult(new SourceBatch<TargetState>([], new SourceCursor(count.ToString())));
        }
    }

    [Fact]
    public async Task RetriesFailedReloadThenResumesIncrementalPolling()
    {
        var clock = new FakeTimeProvider(new DateTimeOffset(2026,12,16,20,59,59,TimeSpan.Zero));
        var source = new Source();
        var services = new ServiceCollection();
        services.AddLogging();
        services.AddSignalR();
        services.AddSingleton<OrderStore>();
        services.AddSingleton<TimeProvider>(clock);
        services.AddSingleton<OrderPublisher>();
        using var provider = services.BuildServiceProvider();
        using var service = new OrderPollingService(new PollingCoordinator(source, provider.GetRequiredService<OrderStore>()),
            provider.GetRequiredService<OrderPublisher>(),
            Options.Create(new IngestionOptions { Reconciliation = new() { DailyTimes = ["05:00:00"] } }),
            clock, NullLogger<OrderPollingService>.Instance);
        using var timeout = new CancellationTokenSource(TimeSpan.FromSeconds(5));
        var reader = source.Calls.Reader;
        await service.StartAsync(timeout.Token);
        Assert.Null(await reader.ReadAsync(timeout.Token));
        clock.Advance(TimeSpan.FromSeconds(2));
        Assert.Null(await reader.ReadAsync(timeout.Token));
        clock.Advance(TimeSpan.FromSeconds(1));
        Assert.False(reader.TryPeek(out _));
        for (int i = 0; i < 20 && !reader.TryPeek(out _); i++)
        {
            await Task.Delay(10, timeout.Token);
            clock.Advance(TimeSpan.FromSeconds(1));
        }
        Assert.Null(await reader.ReadAsync(timeout.Token));
        clock.Advance(TimeSpan.FromSeconds(1));
        Assert.Equal(new SourceCursor("3"), await reader.ReadAsync(timeout.Token));
        await service.StopAsync(timeout.Token);
    }
}
