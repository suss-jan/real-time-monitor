using System.Diagnostics;
using System.Diagnostics.Metrics;
using Monitoring.Application.Services;

namespace Monitoring.Api.Telemetry;

public sealed class MonitorTelemetry : IDisposable
{
    public const string Name = "Independent.AlgoMonitoring";
    private readonly Meter _meter = new(Name);
    public ActivitySource Activities { get; } = new(Name);
    public Histogram<double> PollDuration { get; }
    public Histogram<double> ApplyDuration { get; }
    public Histogram<double> PublishDuration { get; }
    public Histogram<double> EnqueueDuration { get; }
    public Counter<long> PublicationLosses { get; }
    public Counter<long> SourceRows { get; }
    public Counter<long> IncrementalRows { get; }
    public Counter<long> FullReadRows { get; }
    public Counter<long> ChangedRows { get; }
    public Counter<long> Failures { get; }
    private long _lastSuccess;
    public MonitorTelemetry(PublicationBuffer buffer)
    {
        PollDuration = _meter.CreateHistogram<double>("monitor.source.poll.duration", "ms");
        ApplyDuration = _meter.CreateHistogram<double>("monitor.state.apply.duration", "ms");
        PublishDuration = _meter.CreateHistogram<double>("monitor.publication.duration", "ms");
        EnqueueDuration = _meter.CreateHistogram<double>("monitor.publication.enqueue.duration", "ms");
        PublicationLosses = _meter.CreateCounter<long>("monitor.publication.failed.revisions");
        SourceRows = _meter.CreateCounter<long>("monitor.source.rows");
        IncrementalRows = _meter.CreateCounter<long>("monitor.source.incremental.rows");
        FullReadRows = _meter.CreateCounter<long>("monitor.source.full.rows");
        ChangedRows = _meter.CreateCounter<long>("monitor.changed.rows");
        Failures = _meter.CreateCounter<long>("monitor.failures");
        _meter.CreateObservableGauge("monitor.source.ready", () => IsReady ? 1 : 0);
        _meter.CreateObservableGauge("monitor.publication.queue.depth", () => buffer.Count);
    }
    public void MarkSuccess() => Interlocked.Exchange(ref _lastSuccess, Stopwatch.GetTimestamp());
    public bool IsReady
    {
        get
        {
            var last = Interlocked.Read(ref _lastSuccess);
            return last != 0 && Stopwatch.GetElapsedTime(last) < TimeSpan.FromSeconds(5);
        }
    }
    public void Dispose() { Activities.Dispose(); _meter.Dispose(); }
}
