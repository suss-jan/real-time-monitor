# ADR 0004: Incremental quantities, immutable read-model reuse and bounded publication

Status: implemented on backend branch, pending integration review.

## Context
The original foundation rescanned child and schedule collections during evaluation, copied each snapshot list and aggregated the dashboard on every batch, and awaited SignalR on the ingestion loop. This change is a requested pre-benchmark refinement. No measured bottleneck or speedup is asserted.

## Decisions
- Keep source facts authoritative. MonitoredTarget maintains due totals plus sorted pending quantity buckets by effective time. Replacing a same-ID fact subtracts its old contribution and adds the new one. Duplicate records have no effect. Advance pending buckets when the source clock advances, including without new rows. Historical queries still sum observed records; no invented fill/release meaning.
- Retain a single writer. Reuse unchanged read-only list and dashboard objects across publication revisions, never mutate a published snapshot. DetailVersion changes only on observed child/schedule updates; time/price-only changes do not rebuild detail. On a changed list the current design copies its references; dashboard still recomputes on summary or coverage changes. No complex persistent collection or incremental dashboard index yet.
- Use a bounded Channel<DeltaBatch> with one producer and one consumer, FIFO and Wait mode. Default capacity 64 batches is a demo choice, not a latency or byte bound. Ingestion and publication run independently until the buffer is full, then ingestion waits; no coalescing or silent dropping inside the queue. Each publication gets a timeout and one retry; duplicate revisions are safe for existing clients. Repeated transport failure is logged and counted. Snapshot resync restores latest conditions, not every missed transition. Process shutdown or restart may lose queued messages. Durable alert delivery/history, per-client subscriptions and separate reliable notification paths remain out of scope.
- Source reader options live with Infrastructure, worker and publication options with API, alert settings with Domain. One appsettings.json remains the host composition root. Database path override retains migration compatibility.
- Existing revision, session and wire contract are unchanged.

## Tests and measurement
Characterization tests compare running quantities to full sums across duplicate, corrected, future and late observations. Snapshot tests check reference reuse and prior-revision consistency. FIFO tests cover bounded backpressure, open/clear ordering and cancellation. Benchmark the prior foundation and the new branch under equivalent synthetic workloads, recording query, apply, enqueue and publication timings, allocations, queue saturation, latency percentiles and correctness. Do not equate channel admission with delivery. Current polling scans all targets, and changed collections and dashboard work remain measurement candidates.
