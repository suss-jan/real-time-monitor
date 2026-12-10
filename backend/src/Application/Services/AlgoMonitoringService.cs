using Monitoring.Application.DTOs;
using Monitoring.Application.Interfaces.Inbound;
using Monitoring.Domain.Alerts;
using Monitoring.Domain.Entities;
using Monitoring.Domain.Monitoring;

namespace Monitoring.Application.Services;

/// <summary>Coordinates one session writer, alert evaluation and consistent read models.</summary>
public sealed class AlgoMonitoringService(RuleSettings settings) : IMonitoringIngestion, IMonitoringQueries
{
    private readonly object _gate = new();
    private MonitoringState _state = new();
    private AlertLifecycle _alerts = new();
    private readonly Dictionary<string, TargetSummary> _rows = new(StringComparer.Ordinal);
    private readonly Dictionary<string, TargetDetail> _details = new(StringComparer.Ordinal);
    private readonly Dictionary<string, AlertDto> _alertRows = new(StringComparer.Ordinal);
    private readonly Dictionary<string, long> _detailVersions = new(StringComparer.Ordinal);
    private Snapshot? _snapshot;
    private long _revision;
    private string? _session;
    private bool _enriched;

    public Snapshot? GetSnapshot() => Volatile.Read(ref _snapshot);

    public DeltaBatch Apply(SourceBatch batch)
    {
        lock (_gate)
        {
            var reset = _session != batch.SessionId;
            var state = reset ? new MonitoringState() : _state;
            // Reject conflicting observations before replacing the published session.
            var dirty = state.Apply(batch, TimeSpan.FromSeconds(settings.QuoteMaxAgeSeconds));
            if (reset)
            {
                _session = batch.SessionId;
                _revision = 0;
                _state = state;
                _rows.Clear(); _details.Clear(); _detailVersions.Clear();
                _alerts = new AlertLifecycle();
                _alertRows.Clear();
                _enriched = false;
            }
            _enriched |= batch.Metadata.Count > 0;
            var changedRows = new List<TargetSummary>();
            var changedDetails = new List<TargetDetail>();
            var changedAlerts = new List<AlertDto>();
            foreach (var id in dirty)
            {
                var target = _state.Get(id);
                if (target.Parent is null) continue;
                var schedule = ScheduleShortfallRule.Evaluate(target, batch.AsOf, settings);
                var price = PriceRule.Evaluate(target, _state.GetQuote(target), batch.AsOf, settings);
                ApplyAlert(id, schedule.Alert, batch.AsOf, changedAlerts);
                ApplyAlert(id, price.Alert, batch.AsOf, changedAlerts);

                var row = ReadModelProjector.Target(target, schedule, price, _alerts.CountOpen(id));
                if (!_rows.TryGetValue(id, out var old) || old != row)
                {
                    _rows[id] = row;
                    changedRows.Add(row);
                }

                // Details depend on observed child/schedule facts, not time or quote changes.
                if (!_detailVersions.TryGetValue(id, out var version) || version != target.DetailVersion)
                {
                    var detail = ReadModelProjector.Detail(target);
                    _details[id] = detail;
                    _detailVersions[id] = target.DetailVersion;
                    changedDetails.Add(detail);
                }
            }

            // Even heartbeat-only batches advance the publication revision.
            _revision++;
            // Reuse published collections independently. A prior snapshot is immutable to readers.
            var previous = reset ? null : _snapshot;
            var rows = previous is null || changedRows.Count > 0
                ? Array.AsReadOnly(_rows.Values.ToArray()) : previous.Orders;
            var details = previous is null || changedDetails.Count > 0
                ? Array.AsReadOnly(_details.Values.ToArray()) : previous.Details;
            var alerts = previous is null || changedAlerts.Count > 0
                ? Array.AsReadOnly(_alertRows.Values.ToArray()) : previous.Alerts;
            var coverage = _enriched ? "enriched" : "base";
            var dashboard = previous is null || changedRows.Count > 0 || previous.Coverage != coverage
                ? ReadModelProjector.Dashboard(rows, _enriched) : previous.Dashboard;
            var snapshot = new Snapshot(batch.SessionId, _revision, batch.AsOf, coverage, rows, details, alerts, dashboard);
            Volatile.Write(ref _snapshot, snapshot);
            return new DeltaBatch(batch.SessionId, _revision, batch.AsOf, changedRows.AsReadOnly(),
                Array.Empty<string>(), changedDetails.AsReadOnly(), changedAlerts.AsReadOnly(), dashboard);
        }
    }

    private void ApplyAlert(string id, AlertObservation observation, DateTimeOffset now, List<AlertDto> changed)
    {
        if (_alerts.Observe(id, observation, now) is { } alert)
        {
            var row = ReadModelProjector.Alert(alert);
            _alertRows[row.AlertId] = row;
            changed.Add(row);
        }
    }
}
