# Performance engineering — evidence and decisions

This is the permanent record of metric-driven development. All workloads are independent synthetic examples. CI timings vary by runner; they are not production capacity guarantees. Raw logs and databases stay outside Git. Selected JSON reports are checked in with their source commit and profile.

## 001 — Establish baseline and investigate excessive source reads

**Status:** measurement complete; corrective change merged, repeat benchmark pending.
**Evidence:** [initial smoke](https://github.com/suss-jan/real-time-monitor/actions/runs/48471061488), [repeat smoke](https://github.com/suss-jan/real-time-monitor/actions/runs/48471256777).
**Raw reports:** [001](results/001-overlap-smoke.json), [002](results/002-overlap-repeat.json).
Both: 40 requested and achieved WorkOrders/sec, 8 measured seconds, 2 clients, 30 initial Targets, 3 new Targets/sec, 10 schedules per Target, 100 ms simulator batch. Warmup 2 s, drain 2 s.

| Metric | Initial smoke | Repeat smoke | Incremental adapter |
|---|---:|---:|---:|
| Committed WorkOrders | 320 | 320 | Pending |
| Source facts retrieved | 69,483 | 66,459 | Pending |
| Facts / committed WorkOrder | 217.13 | 207.68 | Pending |
| Source query P95 (ms) | 2.277 | 1.501 | Pending |
| State application P95 (ms) | 0.613 | 0.358 | Pending |
| Publication P95 (ms) | 0.345 | 0.159 | Pending |
| Worst client P95 receipt (ms) | 99 | 101 | Pending |
| Worst client P99 receipt (ms) | 105 | 104 | Pending |
| Missing measured WorkOrders / client | 0 | 0 | Pending |
| Revision gaps / client | 0 | 0 | Pending |
| Max sampled queue depth | 0 | 0 | Pending |

**Finding:** source facts include Targets, schedules and children; the ratio is not a pure duplicate count. The old 180 s event-time overlap and unrestricted schedule refresh repeatedly retrieved cached data. The cache and publication timings do not yet justify another refactor.

**Decision:** [ADR 0006](../decisions/0006-append-cursors.md), [PR #12](https://github.com/suss-jan/real-time-monitor/pull/12). Independent append cursors for each SQLite table, retaining atomic clock and full reconciliation. Test-first regression reproduced nonempty idle poll. Backend and full-stack PR checks passed. Merge commit `3c848e028d8e7692cbb5f996e9c9d90e588031d7`. Existing-row updates are recovered on reconciliation; this is not general CDC. Stable positive rowids are a synthetic-source constraint, not a production assumption.

**Verification plan:** repeat identical smoke profile. Expect roughly 584 new facts in the measured window (320 children + 24 Targets + 240 schedules), with boundaries affecting counts. Report incremental and full-read facts separately; do not include a full reconciliation in the normal-poll comparison without labelling it. Require zero missing children and gaps, no backend/publication failures, and achieved rate matching the requested rate before interpreting latency. Compare query, apply, memory and receipt timings; CI variation prevents causal claims from single timings.

## Next experiments (ordered, not completed)

| ID | Reason / question | Experiment | Decision gate |
|---|---|---|---|
| 002 | Did append cursors remove repeated reads? | Identical smoke after merge; record raw report | Confirm fact count tracks new facts and no correctness regression |
| 003 | Does capacity scale with input and session size? | Generator-only supply check, then standard and stress; increase independent synthetic rates, cache size and clients separately; burst vs sustained | Actual committed rate, no gaps/missing facts; compare query/apply/receipt tail latency and allocations |
| 004 | Is repeated full reconciliation costly as session grows? | Long enough run to cross reconciliation boundary; compare incremental vs full metrics | Optimize only if measured spikes matter; retain correction semantics |
| 005 | Does full detail broadcast cause payload or client pressure? | Measure payload, queue and client processing across fanout and growing histories | Scope details or delta design only if evidence warrants; protect alerts and recovery |
| 006 | Is browser rendering/alert delivery meeting intended responsiveness? | DOM probe, then alert transition audit and slow-consumer tests | Distinguish receipt from browser latency and current-state recovery from durable history |

For each future performance change: record hypothesis, baseline commit/profile, measured evidence, proposed change and correctness risk, regression tests, comparable after report, limitations, and next decision. Keep rejected hypotheses and failed experiments too. Do not turn private workload requirements into public profiles. No optimization justified solely by architecture preference.
