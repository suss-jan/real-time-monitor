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
                _rows.Clear(); _details.Clear();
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
                var release = ReleaseRule.Evaluate(target, batch.AsOf, settings);
                var price = PriceRule.Evaluate(target, _state.GetQuote(target), batch.AsOf, settings);
                ApplyAlert(id, release.Alert, batch.AsOf, changedAlerts);
                ApplyAlert(id, price.Alert, batch.AsOf, changedAlerts);

                var row = ReadModelProjector.Target(target, release, price, _alerts.CountOpen(id));
                if (!_rows.TryGetValue(id, out var old) || old != row)
                {
                    _rows[id] = row;
                    changedRows.Add(row);
                }

                var detail = ReadModelProjector.Detail(target);
                if (!_details.TryGetValue(id, out var previous) ||
                    !previous.WorkOrders.SequenceEqual(detail.WorkOrders) ||
                    !previous.Schedule.SequenceEqual(detail.Schedule))
                {
                    _details[id] = detail;
                    changedDetails.Add(detail);
                }
            }

            // Even heartbeat-only batches advance the publication revision.
            _revision++;
            var rows = _rows.Values.ToArray();
            var dashboard = ReadModelProjector.Dashboard(rows, _enriched);
            var snapshot = new Snapshot(batch.SessionId, _revision, batch.AsOf, _enriched ? "enriched" : "base",
                Array.AsReadOnly(rows), Array.AsReadOnly(_details.Values.ToArray()),
                Array.AsReadOnly(_alertRows.Values.ToArray()), dashboard);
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
