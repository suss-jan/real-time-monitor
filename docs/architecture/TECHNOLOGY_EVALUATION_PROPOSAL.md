# Backend technology evaluation & delivery proposal

Technical evaluation and alert-first delivery plan · For detailed application design see [Architecture & Debugging Handbook](ARCHITECTURE_AND_DEBUGGING.md).

## Executive summary

Evaluate Python and .NET on a matched base-mode alerting vertical slice. Neither language is preselected. Choose a single implementation based on evidence for correctness, latency, capacity, readability, deployment and support. Separate prototype acceptance from production approval. Deliver live alert detection, alert list, investigation context, freshness and recovery first; add rich dashboard metrics and order investigation after business validation.

## Architecture

```mermaid
flowchart LR
    SRC["Synthetic source / replay"] --> ING["Read-only incremental adapter"]
    ING --> CACHE["Session cache"]
    CACHE --> RULE["Monitoring rules and alert lifecycle"]
    RULE --> PROJ["Snapshot and delta projections"]
    PROJ --> Q["Bounded publication"]
    Q --> UI["Live alerts and minimal order context"]
```

Keep business rules server-side; the UI displays data. One service with isolated responsibilities, not multiple microservices. Confirm upstream identity, ordering, timing, schedule quantity mode, corrections, lifecycle and valuation semantics before real-source integration.

For actual classes, cache design and interactions, see [Backend comparison — architecture and UML](BACKEND_COMPARISON_ARCHITECTURE.md), including shared source generation and replay.

## Candidate technology

| Dimension | Python | .NET |
|---|---|---|
| Runtime hypothesis | Async I/O can meet modest loads; CPU-bound bytecode can limit conventional CPython threading | JIT, static typing, mature async and parallelism may lower CPU and tails |
| Framework | FastAPI / ASGI + WebSocket | ASP.NET Core / SignalR |
| Maintainability | Type hints, lint, runtime validation; measure rule-change effort | Compiler and explicit contracts; avoid unnecessary abstraction |
| Integration and support | Confirm approved runtime, source library and operations | Confirm approved runtime, source library and operations |

Proposed weights: latency/capacity 35%; correctness/recovery 25%; maintainability/development effort 20%; deployment/support 20%. Score 1–5 using measured evidence. Mandatory correctness, security and platform gates cannot be traded off against scores. No score for an unexecuted test.

## Test protocol

Pair deterministic synthetic replays on the same host, one backend at a time. Pin versions, source facts, batch intervals, rule threshold, session size and client count; report transport differences separately. Warm up, repeat at least three times for decision-grade evidence, capture median and worst observed tail, and retain raw reports. Measure committed vs received IDs, correctness, P50/P95/P99/max latency, query and apply timings, CPU/RSS, queue depth and recovery. Distinguish source availability-to-client receipt from browser paint and alert delivery.

### Test matrix

| ID | Scenario | Acceptance evidence |
|---|---|---|
| P01 | Normal sustained synthetic input | Achieved rate; zero unexplained loss; latency distribution |
| P02 | High sustained input | No growing backlog; latency targets agreed with users |
| P03 | Short burst | Offered vs achieved; queue peak and drain time |
| P04 | Increasing cache/session size | Apply/reconciliation cost, RSS and CPU |
| P05 | Client fanout | Correct revisions, receipt tails and resource usage |
| P06 | Extended soak | Memory trend, failures, stability |
| P07 | Clustered input / auction-like timing | Rule and delivery tails; agreed event semantics |
| P08 | Full reconciliation | Existing-row correction recovery and separate full-read timings |
| F01 | Normal generation | Golden quantities, no false breach |
| F02 | Breach and recovery | Correct alert identity, value, transition and threshold |
| F03 | Delayed/equal-time/out-of-order facts | No lost or double-counted observations |
| F04 | Duplicates and same-ID correction | Idempotency; replace prior quantity |
| F05 | Missing input / terminal parent | Unavailable is not healthy; valid clear reason |
| F06 | Session boundary | No cross-session state leakage |
| R01 | Source unavailable or stalled | Observable stale state and recovery |
| R02 | Backend restart | Rebuild consistent current state |
| R03 | Client disconnect/gap | Resnapshot and consistent current view |
| R04 | Slow client / queue saturation | Bounded queue; observable failure and recovery |
| U01 | User investigates an alert | Reason, order, timestamp and quantities identifiable |
| M01 | Change a rule | Time same edit in both stacks; review clarity/tests |

Pilot implementation: [experiment/python-backend](https://github.com/suss-jan/real-time-monitor/tree/experiment/python-backend/experiments/python-backend). Uses the existing public synthetic profiles (40, 200 and 600 WorkOrders/sec) for an initial short paired replay; equivalent to 2,400, 12,000 and 36,000 WorkOrders/min requested; measured over eight seconds. The initial experiment is base-mode only, uses distinct transport stacks and is not a final technology decision.

## Feature roadmap

| Capability | Initial slice | Subsequent scope |
|---|---|---|
| Alerts | Agreed first rule, severity, threshold, value, timestamps and recovery | Additional rules, acknowledgement, routing and audit |
| Order drill-down | Minimal context explaining an alert | Full schedule/child history and richer investigation |
| Metrics | Alert counts and source freshness | Validated lifecycle/notional and market/strategy metrics |
| Operations | Health, logging, resync | Support runbook, access control and retention |
| Special timing windows | Agree semantics and requirements | Dedicated rules and timing validation |

## Indicative relative schedule

```mermaid
gantt
    title Illustrative development phases (relative weeks)
    dateFormat YYYY-MM-DD
    axisFormat Week %W
    section Evaluate
    Scope and test design :a, 2000-01-03, 7d
    Paired prototype and selection :b, after a, 7d
    section Build
    Core alert pipeline :c, after b, 7d
    Source integration :d, after c, 7d
    Alert interface and controls :e, after d, 7d
    Regression and review :f, after e, 7d
    section Readiness
    Contingency and UAT :g, after f, 14d
```

Illustrative relative sequence only; dates in the diagram are a neutral calendar anchor, not an actual delivery commitment. Run access/platform/governance requests in parallel. If actual source access is blocked, demonstrate replay-based MVP and rebaseline integration and UAT. Production requires separate approval.

## Risks and approval gates

Confirm source access and semantics, approved runtime/client library, infrastructure and deployment process, reviewers and users, numerical latency criteria, actual input units and burst distribution. Approve evaluation method, first alert scope, dependencies and review gates. Maintain one selected implementation after the experiment. Do not claim readiness from synthetic results alone.

References: [.NET support](https://learn.microsoft.com/en-us/dotnet/core/releases-and-support), [ASP.NET Core performance](https://learn.microsoft.com/en-us/aspnet/core/fundamentals/best-practices), [Python threading](https://docs.python.org/3/library/threading.html), [optional free-threaded Python](https://docs.python.org/3/howto/free-threading-python.html).

## Initial pilot evidence

Six paired trials passed final state and measured child delivery checks. Peak actual input was 599.75 WorkOrders/s (35,985/min equivalent). Both handled the supplied rate; this is not a capacity ceiling. The Python pilot has narrower feature coverage than the .NET application. See the [full results, measurement boundaries and parity assessment](../performance/PYTHON_DOTNET_COMPARISON.md).

![Source write to client receipt — P95](../performance/figures/receipt-p95.svg)

![Cache update, rule evaluation and read-model projection — P95](../performance/figures/state-processing-p95.svg)

![Backend process resident memory — sampled peak](../performance/figures/memory-rss.svg)

.NET's state-processing stage is faster; Python's observed process resource use is lower. Both candidates remain credible. Final selection requires repeated longer trials, matched feature coverage, exact alert-transition and latency checks, and approved deployment/source compatibility.
