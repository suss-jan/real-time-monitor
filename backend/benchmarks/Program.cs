using BenchmarkDotNet.Attributes;
using BenchmarkDotNet.Running;
using Monitoring.Application.Services;
using Monitoring.Domain.Alerts;
using Monitoring.Domain.Entities;
using Monitoring.Domain.Monitoring;

BenchmarkSwitcher.FromAssembly(typeof(CacheBenchmarks).Assembly).Run(args);

[MemoryDiagnoser]
public class CacheBenchmarks
{
    [Params(10, 100, 1000)] public int Children { get; set; }
    private MonitoredTarget _target = null!;
    private readonly DateTimeOffset _now = new(2030, 1, 2, 10, 0, 0, TimeSpan.Zero);
    private readonly RuleSettings _settings = new();

    [GlobalSetup]
    public void Setup()
    {
        var state = new MonitoringState();
        var parent = new ParentOrder("DEMO-T", "FICTION-A", "HK", "VWAP", "Buy", Children * 100L, _now);
        var schedule = new SchedulePoint("DEMO-S", parent.TargetId, _now, parent.Quantity);
        var children = Enumerable.Range(0, Children).Select(i =>
            new WorkOrder($"DEMO-W-{i}", parent.TargetId, schedule.ScheduleId, 100, 20m, "New", _now)).ToArray();
        state.Apply(new SourceBatch("demo", _now, [parent], [schedule], children, [], []), TimeSpan.FromMinutes(5));
        _target = state.Get(parent.TargetId);
    }

    [Benchmark(Baseline = true)]
    public long ScanQuantity() => _target.WorkOrders.Where(w => w.GeneratedAt <= _now).Sum(w => w.Quantity);

    [Benchmark]
    public long CachedQuantity() => _target.GeneratedQuantityAt(_now);

    [Benchmark]
    public ScheduleEvaluation EvaluateSchedule() => ScheduleShortfallRule.Evaluate(_target, _now, _settings);
}

[MemoryDiagnoser]
public class IngestionBenchmarks
{
    [Params(100, 1000)] public int Targets { get; set; }
    private AlgoMonitoringService _service = null!;
    private SourceBatch _heartbeat = null!;
    private SourceBatch _updateA = null!;
    private SourceBatch _updateB = null!;
    private bool _toggle;

    [GlobalSetup]
    public void Setup()
    {
        var now = new DateTimeOffset(2030, 1, 2, 10, 0, 0, TimeSpan.Zero);
        var parents = Enumerable.Range(0, Targets).Select(i =>
            new ParentOrder($"DEMO-T-{i}", "FICTION-A", "HK", "VWAP", "Buy", 1000, now)).ToArray();
        var schedules = parents.Select(p => new SchedulePoint(p.TargetId + "-S", p.TargetId, now, 500)).ToArray();
        var child = new WorkOrder("DEMO-W", parents[0].TargetId, schedules[0].ScheduleId, 100, 20m, "New", now);
        _service = new(new RuleSettings());
        _service.Apply(new("demo", now, parents, schedules, [child], [], []));
        _heartbeat = new("demo", now, [], [], [], [], []);
        _updateA = new("demo", now, [], [], [child with { Quantity = 200 }], [], []);
        _updateB = new("demo", now, [], [], [child with { Quantity = 100 }], [], []);
    }

    [Benchmark]
    public long Heartbeat() => _service.Apply(_heartbeat).Revision;

    // Alternate a real same-ID correction so measured operations are not duplicate no-ops.
    [Benchmark]
    public long CorrectOneTarget()
    {
        _toggle = !_toggle;
        return _service.Apply(_toggle ? _updateA : _updateB).Revision;
    }
}
