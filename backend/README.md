# Algo Monitoring — .NET backend

Requires .NET 10 SDK and a NEW fictional database from data-generator. This is a localhost-only educational demo, not a production service.

From the repository root:

```sh
python data-generator/generator.py --db demo.db
dotnet test backend/ExecutionMonitoring.slnx
dotnet run --project backend/src/Api -- --urls http://127.0.0.1:5080 --Ingestion:DatabasePath "$(pwd)/demo.db"
```

Use an absolute database path (PowerShell: `"$PWD/demo.db"`). The API connects with SQLite ReadOnly mode. The generator is the only writer. Browse http://127.0.0.1:5080/api/monitoring/snapshot, /health/ready, and the SignalR hub /hubs/monitoring. The JSON shape matches the TypeScript contract. Use the integration branch for the real frontend transport; the frontend foundation uses a mock.

## Scope
- Four project layers: Domain, Application, Infrastructure, API. Infrastructure contains both outbound adapters (read-only SQLite and SignalR publication). The API hosts inbound HTTP and polling; the application owns narrow ports. See [architecture v0.4](../docs/architecture/v0.4.md).
- Source cursor with overlap + periodic full reconciliation. The simulator has a generated-time index and UTC timestamps. Schedules and metadata refresh on initial load, new targets or reconciliation. The committed synthetic source clock is the query horizon; this is not a general assumption about other databases.
- Single writer; cached parent and detail projections; source-clock evaluation of schedule boundaries; instrument-target relationship index.
- Gross generated quantity is a proxy. No actual fills, parent changes, order lifecycle events, production connectivity or execution APIs.
- SignalR sends contiguous revisions and heartbeats. Full snapshots are consistent at each revision. Alert and row updates are emitted together. Detail history is broadcast in this demo, not scoped yet.
- Configurable rule thresholds. Unknown reference/quote data does not create or clear a breach. Previously open alerts retain their last observation while data is unavailable. A terminal target closes an applicable alert as NoLongerApplicable, not Recovered.
- Built-in metrics and traces, optional OTLP exporter via OTEL_EXPORTER_OTLP_ENDPOINT; no technical metrics in business UI.

The initial implementation copies read-model arrays per poll and scans schedule boundaries. Publication is sequential with a timeout; a production implementation may need a bounded coalescing queue, scoped detail subscriptions and separate alert delivery. No latency guarantees or load-test results. Do not expose it publicly as a service without authentication, authorization, origin policy and security review.
