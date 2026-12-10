using System.Diagnostics;
using System.Diagnostics.Metrics;
using System.Text.Json;

namespace Monitoring.Api.Telemetry;

/// <summary>Opt-in local benchmark capture. Not enabled in normal application runs.</summary>
public sealed class BenchmarkMetrics(IConfiguration configuration) : BackgroundService
{
    private sealed record Point(long at, string name, double value);
    private readonly object _gate = new();
    private readonly List<Point> _points = [];
    private const int Limit = 1_000_000;

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        var path = configuration["Benchmark:MetricsPath"];
        if (string.IsNullOrWhiteSpace(path)) return;
        using var listener = new MeterListener();
        listener.InstrumentPublished = (instrument, l) =>
        {
            if (instrument.Meter.Name == MonitorTelemetry.Name) l.EnableMeasurementEvents(instrument);
        };
        listener.SetMeasurementEventCallback<double>((i,v,_,_) => Add(i.Name,v));
        listener.SetMeasurementEventCallback<long>((i,v,_,_) => Add(i.Name,v));
        listener.SetMeasurementEventCallback<int>((i,v,_,_) => Add(i.Name,v));
        listener.Start();
        using var timer = new PeriodicTimer(TimeSpan.FromSeconds(1));
        using var process = Process.GetCurrentProcess();
        try
        {
            while (await timer.WaitForNextTickAsync(stoppingToken))
            {
                listener.RecordObservableInstruments();
                process.Refresh();
                Add("benchmark.working_set.bytes", process.WorkingSet64);
                Add("benchmark.gc.allocated_total.bytes", GC.GetTotalAllocatedBytes());
                Add("benchmark.gc.gen0.total", GC.CollectionCount(0));
                Add("benchmark.gc.gen1.total", GC.CollectionCount(1));
                Add("benchmark.gc.gen2.total", GC.CollectionCount(2));
            }
        }
        catch (OperationCanceledException) when (stoppingToken.IsCancellationRequested) { }
        finally
        {
            listener.Dispose();
            lock (_gate) File.WriteAllText(path, JsonSerializer.Serialize(_points));
        }
    }

    private void Add(string name, double value)
    {
        lock (_gate)
        {
            if (_points.Count < Limit) _points.Add(new(DateTimeOffset.UtcNow.ToUnixTimeMilliseconds(),name,value));
        }
    }
}
