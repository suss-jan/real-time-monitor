# Known problems and planned work

## Reproduced on 26 December 2026

- Any error during a normal read stops the whole backend. Only the daily full reload retries.
- If the source table is cleared and refilled with fewer rows, old orders stay on screen and new ones are missing until the full reload at 05:00 Hong Kong time.
- Symbol, side, strategy, market, client and filled % are blank on the order screen. The backend reads only the date, time, server ID, order ID and state.

## Backend review list

| Priority | Finding and action | Effort | Expected benefit |
|---|---|---|---|
| First | OrderPollingService retries scheduled failures only on this branch. Compare the local ExecuteWithRetryAsync. Test timeout on normal poll, cancellation and provider-specific transient errors. Retry reads from the last applied checkpoint. | Small | Prevent worker exit |
| First | OrderStore.Apply holds one lock and coalesces net changes. PollingCoordinator reads Version later. Keep a single writer and return version plus changes inside one lock before any background reconciliation. Keep both Apply overloads. | Small | Prevent mislabelled deltas |
| First | SQLite seq can repeat after DELETE. KDB row offsets can also go stale. Test empty, gradual and rapid refill resets with reused IDs. Agree a source generation or HKT boundary and reconcile from a consistent full snapshot. | Medium | Avoid silent gaps |
| Next | SqliteOrderAdapter materialises all unseen events. Page incremental reads and drain backlog, keeping reconciliation separate. Build one replacement and swap once. | Medium | Bound peak memory |
| Next | liveOrders.ts buffers pending messages during snapshot loads. Cap by rows or bytes and resnapshot on overflow. Distinguish poll freshness from grid synchronisation. | Small | Bound client memory |
| Next | Awaited SendAsync preserves order but may delay polling. Measure send duration first. Consider a deadline, then a bounded single-reader channel with explicit reset on overflow only if needed. | Medium | Limit slow-client impact |
| Later | Compare scratch dictionary reuse under the store lock and readonly record struct TargetStateChange. Keep TargetKey as a small struct, immutable class states, generic SourceBatch and independent asynchronous payloads. Limit retained capacity. | Small | Reduce GC if measured |
| Later | Retain AG Grid transactions. Profile validation key strings, React header updates, cell renderers and asynchronous transactions with pending-key handling. | Medium | Improve burst rendering |
| Later | Keep JSON. Compare SignalR MessagePack on enriched payloads with date, casing and missing-value tests. Protobuf adds a custom protocol and is deferred. | Medium | Potential bandwidth savings |

Never roll back committed ingestion after a broadcast failure. Some clients may already have received that version. A newer heartbeat, version gap, reset or reconnect recovers through REST. The temporary before dictionary only tracks touched keys. No second persistent history is required. Future target enrichment should join touched keys from two current dictionaries and tolerate either arrival order. Defer backend business metrics.

Recorded baseline on the Linux review machine with a single browser, 20 paced batches of 500 events and 5,000 final keys. Median 492 ms, p95 506 ms, maximum 511 ms from commit callback to visible count. This does not measure every cell repaint, saturation, GC or 20 concurrent users.
