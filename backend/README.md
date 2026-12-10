# Algo Monitoring — .NET backend

Requires .NET 10 SDK and a NEW fictional database from data-generator. This is a localhost-only educational demo, not a production service.

From the repository root:

```sh
uv sync
uv run python data-generator/generator.py
dotnet test backend/ExecutionMonitoring.slnx
dotnet run --project backend/src/Api -- --urls http://127.0.0.1:5080
```

The default DB path resolves against the API content root to repository-root demo.db. Stop the backend before resetting the simulator. An absolute --DataSource:Sqlite:DatabasePath override remains available. The API connects with SQLite ReadOnly mode. The generator is the only writer. Browse http://127.0.0.1:5080/api/monitoring/snapshot, /health/ready, and the SignalR hub /hubs/monitoring. The JSON shape matches the TypeScript contract. Use integrated-testing for the complete application; the frontend requires a valid backend snapshot.

## Scope
- Four project layers: Domain, Application, Infrastructure, API. Infrastructure contains both outbound adapters (read-only SQLite and SignalR publication). The API hosts inbound HTTP and polling; the application owns narrow ports. See [architecture v0.4](../docs/architecture/v0.4.md).
- Independent append positions per synthetic SQLite table. Each normal poll reads only rows with rowid above the accepted cursor, inside one read transaction with the committed source clock. Initial/session reads and periodic reconciliation still load all facts; same-ID corrections are recovered by reconciliation. No event-time overlap or global schedule refresh on ordinary polls. Requires append-only rows with positive stable rowids, no deletion/reuse/VACUUM while running; not a claim about another source.
- Single writer; cached parent and detail projections; source-clock evaluation of schedule boundaries; instrument-target relationship index.
- Gross generated quantity measures observed generation, not actual release or fills. No actual fills, parent changes, order lifecycle events, production connectivity or execution APIs.
- SignalR sends contiguous revisions and heartbeats. Full snapshots are consistent at each revision. Alert and row updates are emitted together. Detail history is broadcast in this demo, not scoped yet.
- Configurable rule thresholds. Unknown reference/quote data does not create or clear a breach. Previously open alerts retain their last observation while data is unavailable. A terminal target closes an applicable alert as NoLongerApplicable, not Recovered.
- Built-in metrics and traces, optional OTLP exporter via OTEL_EXPORTER_OTLP_ENDPOINT; no technical metrics in business UI.

Current-clock quantities use running totals and indexed pending effective times. Unchanged read-model collections and dashboard are reused across revisions. A bounded FIFO publication worker delivers updates independently until saturation applies backpressure. Delivery retries once before recording a failure; snapshot recovery restores latest state, not durable alert history. See [ADR 0004](../docs/decisions/0004-cache-publication.md). No latency guarantees; see [measured synthetic results](../docs/performance/PERFORMANCE.md). Do not expose it publicly as a service without authentication, authorization, origin policy and security review.

## Configuration ownership
One host appsettings.json contains Ingestion (poll and reconcile), DataSource:Sqlite (path and command timeout), Alerts (domain rule settings), and Publication (queue capacity and send timeout). Use --DataSource:Sqlite:DatabasePath or DataSource__Sqlite__DatabasePath. The old Ingestion:DatabasePath override remains supported and takes precedence if supplied; remove it when migrating. Other moved settings must use their new sections. Defaults are independent demo choices, not production requirements.
