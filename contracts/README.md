# Algo Monitoring transport contract v1

This is an independent synthetic demo. The TypeScript reference is at frontend/src/shared/contracts/monitoring.ts. All quantities are units of an individual instrument, not cross-instrument totals. Prices and currency are explicit; unavailable values are null. All timestamps are ISO 8601 UTC. IDs are stable within a session. A source-generated quantity is not a fill.

## Snapshot and changes
A snapshot contains a session ID, monotonically increasing publication revision, source as-of time, parent summaries, detail records, alert state and dashboard summary. A delta represents one contiguous revision and contains row upserts/removals, detail replacements, alert transitions and a consistent dashboard summary. Snapshot replaces state atomically. Unknown sessions, revision gaps and reconnects require a new snapshot; ignore duplicate or older revisions in the same session. Buffer incoming deltas while fetching the snapshot; cap the buffer. Production detail subscriptions should be scoped to the selected order instead of broadcasting full history. The frontend consumes backend-only state; explicit contract fixtures remain in automated tests.

## Demo endpoints
- GET /api/monitoring/snapshot
- GET /api/monitoring/orders/{targetId}
- SignalR hub /hubs/monitoring, event MonitoringDelta

The independent .NET backend implements these routes. The live adapter checks envelope shape; comprehensive runtime schema validation remains a future hardening task. No order amendment or execution APIs. Technical telemetry is not part of this contract.

## Additive alert field
AlertDto and the TypeScript Alert contract accept optional clearReason: null for an open alert, Recovered when a healthy measurement clears the condition, or NoLongerApplicable when an observed condition ceases to apply (for example a terminal parent). On the latter, observedValue is the last measured value, not evidence of recovery. A missing or stale input preserves the last alert; it does not clear it. IDs remain stable per session/target/rule; reopening updates openedAt. This is current/latest state, not a durable occurrence history. Acknowledgement and audit history remain deferred.

## Coordinated schedule-shortfall identifier
The ruleId for schedule shortfall is now `schedule-shortfall` rather than `release`, so its alertId suffix also changes. Update backend and frontend together; reconnect to a fresh snapshot. Other DTO fields, thresholds and formula are unchanged. `expectedQuantity` is due planned quantity; `generatedQuantity` is observed gross WorkOrder quantity, not proof of release or fills.

`dashboard.generationPending` is an additive generation-progress count (gross generated quantity below parent quantity, excluding known terminal orders). It is distinct from `active`, which requires authoritative parent lifecycle. Base UI displays Pending generation / Total Orders instead of unavailable active. Older payloads omit the new field and display —.
