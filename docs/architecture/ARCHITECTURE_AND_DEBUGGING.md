# Algo Monitoring — Architecture & Debugging Handbook

**As-built reference · 10 December 2026 · independent synthetic application**

Application baseline: [integrated-testing @ 3930171](https://github.com/suss-jan/real-time-monitor/tree/3930171099df9dd02fab07dc8b3bee2295ccfa40) · [passing integration CI](https://github.com/suss-jan/real-time-monitor/actions/runs/48493555181).

This is the consolidated engineering reference for understanding and debugging the system. It describes the pinned application baseline, not the historical application files on this documentation branch, and not an independently verified local copy. All data and source identifiers are fictional. No production upstream schema, endpoints, proprietary information or capacity assumptions are included.

## Reading map

| Question | Section |
|---|---|
| How does the application work end to end? | [1. System architecture](#1-system-architecture) |
| Which process or class owns each responsibility? | [2. Runtime and ownership](#2-runtime-and-ownership) |
| How are Targets, schedules and WorkOrders generated? | [3. Source model and simulator](#3-source-model-and-simulator) |
| How is data retrieved incrementally? | [4. Ingestion and cursor design](#4-ingestion-and-cursor-design) |
| What is held in memory and why? | [5. Domain state cache](#5-domain-state-cache), [6. Read-model cache](#6-read-model-cache) |
| How are statuses and alerts calculated? | [7. Rules and alert lifecycle](#7-rules-and-alert-lifecycle) |
| Where does each dashboard number come from? | [8. Dashboard metrics](#8-dashboard-metrics) |
| How does React receive and render changes? | [9. Publication and frontend](#9-publication-and-frontend) |
| How can I debug a wrong number or a frozen screen? | [10. Debugging playbook](#10-debugging-playbook), [11. Trace one Target](#11-trace-one-target) |
| What is verified and what remains open? | [12. Performance and engineering limits](#12-performance-and-engineering-limits) |

## 1. System architecture

The application is a read-only monitoring service. It observes synthetic facts, derives monitoring interpretations, and publishes a consistent current view. It does not execute, amend or cancel orders.

```mermaid
flowchart TD
    subgraph Source["Development source"]
        G["Python simulator<br/>YAML + scheduler"] -->|"atomic facts + source clock"| DB[("SQLite / WAL<br/>demo.db")]
    end
    subgraph Backend["One .NET backend process"]
        W["IngestionWorker"] -->|"read request + cursor"| A["SqliteSource"]
        A -->|"read only"| DB
        A -->|"SourceBatch + next cursor"| W
        W -->|"Apply batch"| D["MonitoringState<br/>MonitoredTarget aggregates"]
        D -->|"dirty Target IDs"| R["ScheduleShortfallRule<br/>PriceRule + AlertLifecycle"]
        R --> P["ReadModelProjector<br/>summary, detail, dashboard"]
        P --> S["Immutable snapshot"]
        P --> Q["Bounded FIFO<br/>DeltaBatch"]
        Q --> PUB["PublicationWorker<br/>SignalRPublisher"]
        S --> API["MonitoringController"]
    end
    subgraph Browser["React browser"]
        API -->|"HTTP snapshot"| T["LiveTransport"]
        PUB -->|"SignalR MonitoringDelta"| T
        T --> F["MonitoringStore"]
        F --> U["Dashboard / AG Grid / Alerts"]
    end
    classDef store fill:#e0f2fe,stroke:#0369a1,color:#123
    class DB,D,S,Q,F store
```

There are three caches: domain state (correctness), projected read models (safe and efficient delivery), and browser state (responsive presentation). SQLite is the synthetic source of facts; the caches are in memory and can be rebuilt. The publication queue is not a durable store.

## 2. Runtime and ownership

From the application baseline's repository root:

```sh
uv run --locked python run.py setup
uv run --locked python run.py
python run.py verify
uv run --locked python run.py --skip-verify
```

```mermaid
sequenceDiagram
    participant L as run.py
    participant G as Generator
    participant B as .NET API :5080
    participant F as Vite :5173
    L->>L: Verify runtime files, build API project
    L->>G: Start generator and reset recognized demo DB
    G-->>L: Source ready
    L->>B: Start Release backend
    L->>B: GET /health/ready until 200
    L->>F: Start frontend
    F-->>L: HTTP ready
    Note over L,F: Ctrl+C stops frontend, backend, then generator
```

Open http://127.0.0.1:5173. Logs: `.run-logs/generator.log`, `backend.log`, `frontend.log`. Finite generator completion also stops the stack. Python and uv are development-only; no Python runtime is needed for the intended .NET/static frontend deployment.

### Logical dependencies, not separate network services

```mermaid
flowchart LR
    API["API<br/>composition root and inbound host"] --> APP["Application<br/>use cases, ports, DTOs"]
    API --> INF["Infrastructure<br/>SQLite and SignalR adapters"]
    INF --> APP
    APP --> DOM["Domain<br/>facts, invariants and rules"]
    UI["Frontend"] -. "HTTP / SignalR contract" .-> API
    INF -. "implements outbound ports" .-> APP
```

| Owner | Responsibility | Code at pinned baseline |
|---|---|---|
| Launcher | Local process orchestration, preflight, build | [run.py](https://github.com/suss-jan/real-time-monitor/blob/3930171099df9dd02fab07dc8b3bee2295ccfa40/run.py) |
| API | Dependency injection, polling, HTTP and publication workers | [Program.cs](https://github.com/suss-jan/real-time-monitor/blob/3930171099df9dd02fab07dc8b3bee2295ccfa40/backend/src/Api/Program.cs), [IngestionWorker](https://github.com/suss-jan/real-time-monitor/blob/3930171099df9dd02fab07dc8b3bee2295ccfa40/backend/src/Api/Workers/IngestionWorker.cs) |
| Application | Single-writer orchestration, ports, projections, snapshots | [AlgoMonitoringService](https://github.com/suss-jan/real-time-monitor/blob/3930171099df9dd02fab07dc8b3bee2295ccfa40/backend/src/Application/Services/AlgoMonitoringService.cs) |
| Domain | Identity, observations, time-effective quantities and monitoring rules | [MonitoringState](https://github.com/suss-jan/real-time-monitor/blob/3930171099df9dd02fab07dc8b3bee2295ccfa40/backend/src/Domain/Monitoring/MonitoringState.cs), [MonitoredTarget](https://github.com/suss-jan/real-time-monitor/blob/3930171099df9dd02fab07dc8b3bee2295ccfa40/backend/src/Domain/Monitoring/MonitoredTarget.cs) |
| Infrastructure | Read-only access and SignalR send | [SqliteSource](https://github.com/suss-jan/real-time-monitor/blob/3930171099df9dd02fab07dc8b3bee2295ccfa40/backend/src/Infrastructure/Adapters/Outbound/SqliteSource.cs), [SignalRPublisher](https://github.com/suss-jan/real-time-monitor/blob/3930171099df9dd02fab07dc8b3bee2295ccfa40/backend/src/Infrastructure/Adapters/Outbound/SignalRPublisher.cs) |
| Frontend | Transport, store, rendering and interaction | [MonitoringStore](https://github.com/suss-jan/real-time-monitor/blob/3930171099df9dd02fab07dc8b3bee2295ccfa40/frontend/src/stores/monitoringStore.ts), [DashboardPage](https://github.com/suss-jan/real-time-monitor/blob/3930171099df9dd02fab07dc8b3bee2295ccfa40/frontend/src/features/dashboard/DashboardPage.tsx) |

Both IMonitoringIngestion and IMonitoringQueries resolve to the same singleton AlgoMonitoringService.

## 3. Source model and simulator

```mermaid
erDiagram
    TARGET ||--o{ EXPECTED_SCHEDULE : plans
    TARGET ||--o{ WORK_ORDER : generates
    EXPECTED_SCHEDULE ||--o{ WORK_ORDER : associated_with
    TARGET ||--o| TARGET_METADATA : optionally_has
    TARGET {
        string target_id PK
        string symbol
        string exchange
        string algo
        string side
        int qty
        string created_at
    }
    EXPECTED_SCHEDULE {
        string schedule_id PK
        string target_id FK
        string expected_at
        int expected_qty
    }
    WORK_ORDER {
        string workorder_id PK
        string target_id FK
        string schedule_id FK
        int quantity
        string generated_at
        string available_at
        float price
        string status
    }
    TARGET_METADATA {
        string target_id PK
        string currency
        float reference_price
        string reference_at
        string parent_status
    }
    MARKET_PRICE {
        string price_id PK
        string symbol
        string exchange
        string currency
        string observed_at
        string available_at
        float price
    }
    SOURCE_CLOCK {
        string session_id PK
        string as_of
        int completed
    }
```

Source schema: [data-generator/schema.sql](https://github.com/suss-jan/real-time-monitor/blob/3930171099df9dd02fab07dc8b3bee2295ccfa40/data-generator/schema.sql). MarketPrice is optional and joined logically by instrument, market and currency, not a foreign key. SourceClock has exactly one row per synthetic database.

| Timestamp | Meaning |
|---|---|
| expected_at | Effective planned time, per-point quantity |
| Internal eligibility time | Earliest simulated generation opportunity; not a release fact |
| generated_at | When child generation was simulated |
| available_at | Writer batch timestamp just before commit, approximate visibility |
| source_clock.as_of | Authoritative evaluation time of accepted source snapshot |

### Generator workflow

```mermaid
flowchart TD
    C["config.yaml / config.py"] --> T["Create parents<br/>initial + paced arrivals"]
    T --> S["Split parent quantity into schedule points"]
    S --> H["Split each point into positive children"]
    H --> O{"Omit child?"}
    O -->|yes| X["Count omission"]
    O -->|no| P["Pending eligibility min-heap<br/>expected time plus or minus deviation"]
    P -->|"due and within batch budget"| V["Visibility min-heap<br/>delay simulated"]
    V -->|"visibility due"| B["Commit visible children"]
    T --> B
    S --> B
    B --> DB[("SQLite transaction<br/>facts + source_clock")]
```

[generator.py](https://github.com/suss-jan/real-time-monitor/blob/3930171099df9dd02fab07dc8b3bee2295ccfa40/data-generator/generator.py) drives 100 ms batches; [scheduler.py](https://github.com/suss-jan/real-time-monitor/blob/3930171099df9dd02fab07dc8b3bee2295ccfa40/data-generator/scheduler.py) owns both heaps. [storage.py](https://github.com/suss-jan/real-time-monitor/blob/3930171099df9dd02fab07dc8b3bee2295ccfa40/data-generator/storage.py) creates the WAL database, holds a writer lock, and refuses unrecognized database resets. Stop all readers before resetting, do not manually remove journal sidecars; a fresh session is created.

### Functional default workload

| Setting | Value |
|---|---:|
| Initial Targets / arrivals per second | 10 / 5 |
| Schedule points / interval | 10 / 1 second |
| Children per schedule / generation cap | 2 / 150 per second |
| Late probability / omitted probability | 10% / 2% |
| Visibility delay | 0–100 ms |
| Market data | Off |
| Duration | 120 s (0 = continuous) |

Expected sustained child demand = 5 × 10 × 2 × (1 − 0.02) = **98/sec**. The old default demanded 196/sec against capacity 150/sec. That necessarily grows backlog; it is not a monitoring defect. Initial bursts, random delays and omissions can still produce late orders in the new defaults. The cap is not a guaranteed achieved rate. Inspect generator logs for requested, generated, committed, pending and visibility-pending counts. Configuration: [data-generator/config.yaml](https://github.com/suss-jan/real-time-monitor/blob/3930171099df9dd02fab07dc8b3bee2295ccfa40/data-generator/config.yaml).

## 4. Ingestion and cursor design

```mermaid
sequenceDiagram
    participant W as IngestionWorker
    participant A as SqliteSource
    participant DB as SQLite
    participant E as AlgoMonitoringService
    participant Q as PublicationBuffer
    W->>A: Read(cursor, reconcile)
    A->>DB: Begin read transaction
    A->>DB: Read session and source clock
    loop Each of five fact tables
        A->>DB: SELECT ... WHERE rowid > accepted offset
        DB-->>A: Newly appended rows
    end
    A->>DB: Commit read transaction
    A-->>W: SourceBatch and proposed NextCursor
    W->>E: Apply(batch)
    alt Successful application
        E-->>W: DeltaBatch
        W->>W: Accept NextCursor
        W->>Q: Enqueue; wait only if full
    else Rejected batch or source unavailable
        W->>W: Log, retain accepted cursor, back off
    end
    W->>W: Delay 100 ms, then repeat
```

Each table has an independent cursor: Target, Schedule, Metadata, WorkOrder and Quote. SQLite connection is persistent and read-only. The clock and facts share a consistent deferred read transaction.

```sql
SELECT workorder_id, target_id, schedule_id, quantity,
       price, status, generated_at, rowid
FROM work_order
WHERE rowid > $after
ORDER BY rowid;
```

```mermaid
flowchart TD
    START["Read source clock"] --> RESET{"New session, first read,<br/>or reconciliation due?"}
    RESET -->|yes| FULL["Read from rowid 0<br/>all five tables"]
    RESET -->|no| INC["Read after accepted offsets<br/>only new records"]
    INC --> APPLY["Apply facts + advance clock"]
    FULL --> APPLY
    APPLY --> OK{"Apply succeeds?"}
    OK -->|yes| NEXT["Commit next offsets in worker memory"]
    OK -->|no| RETRY["Retain prior offsets<br/>retry on next cycle"]
```

A delayed or equal-event-time observation is not missed because its append position is new. An idle poll returns zero fact rows but still advances time-dependent rules. Full reconciliation every 30 seconds also retrieves existing-row corrections; it is not immediate CDC or deletion detection. No DELETE, rowid reuse, VACUUM or hot DB replacement while running. A future external adapter requires its own verified ingestion watermark/change-feed semantics.

[Host settings](https://github.com/suss-jan/real-time-monitor/blob/3930171099df9dd02fab07dc8b3bee2295ccfa40/backend/src/Api/appsettings.json): PollIntervalMs 100 (delay after processing, not a fixed deadline), ReconciliationIntervalSeconds 30, database path `../../../demo.db` relative to API content root, command timeout 1 second. Legacy `Ingestion:DatabasePath` override takes precedence. On handled SQLite/invalid-batch failure the worker logs and backs off 500 ms before normal delay.

Source: [backend/src/Infrastructure/Adapters/Outbound/SqliteSource.cs](https://github.com/suss-jan/real-time-monitor/blob/3930171099df9dd02fab07dc8b3bee2295ccfa40/backend/src/Infrastructure/Adapters/Outbound/SqliteSource.cs), [SourceCursor and SourceOffsets](https://github.com/suss-jan/real-time-monitor/blob/3930171099df9dd02fab07dc8b3bee2295ccfa40/backend/src/Application/Interfaces/Outbound/ISourceReader.cs), [backend/src/Api/Workers/IngestionWorker.cs](https://github.com/suss-jan/real-time-monitor/blob/3930171099df9dd02fab07dc8b3bee2295ccfa40/backend/src/Api/Workers/IngestionWorker.cs).

## 5. Domain state cache

### Session-level index and per-Target aggregate

```mermaid
flowchart TD
    MS["MonitoringState<br/>session AsOf"] --> TARGETS["_targets: Dictionary<br/>TargetId → MonitoredTarget"]
    MS --> OWN["_childOwners / _scheduleOwners<br/>child or schedule ID → TargetId"]
    MS --> QUOTE["_quotes<br/>(symbol, market, currency) → latest quote"]
    MS --> REV["_instrumentTargets<br/>(symbol, market) → Target IDs"]
    TARGETS --> A["MonitoredTarget A"]
    TARGETS --> B["MonitoredTarget B"]
    A --> P["Parent + optional Metadata"]
    A --> FACT["_schedules / _workOrders<br/>ID → latest observed fact"]
    A --> TOTAL["_expected / _generated<br/>running due totals"]
    A --> PEND["_pendingExpected / _pendingGenerated<br/>SortedDictionary time → quantity"]
    A --> VER["DetailVersion"]
    QUOTE -->|"quote change"| REV
    REV -->|"affected IDs"| TARGETS
```

| Structure | Purpose and update behavior |
|---|---|
| _targets | Direct Target ID lookup; aggregate created on first observation |
| _childOwners / _scheduleOwners | Reject conflicting ownership; orphan observations may wait for parent |
| _quotes | Latest quote; reject older quote and lower/equal tie-break ID at same time |
| _instrumentTargets | Reverse index to mark affected Targets dirty on quote changes |
| _schedules / _workOrders | Authoritative observed records for duplicate detection, corrections, details and historical quantity queries |
| _expected / _generated | O(1) quantity lookup at current evaluation time |
| _pendingExpected / _pendingGenerated | Future effective-time quantity buckets, drained in time order |
| DetailVersion | Increments on child/schedule fact changes; skips detail rebuild on time/price-only changes |

### How an observation changes the cache

```mermaid
flowchart TD
    IN["Observe child or schedule"] --> OWN{"Identity belongs to same Target?"}
    OWN -->|no| BAD["Reject conflicting batch"]
    OWN -->|yes| DUP{"Same ID and identical record?"}
    DUP -->|yes| NO["No change"]
    DUP -->|no| OLD{"Existing record with same ID?"}
    OLD -->|yes| SUB["Subtract old quantity<br/>from its prior due or future bucket"]
    OLD -->|no| WHEN{"Effective time <= current AsOf?"}
    SUB --> WHEN
    WHEN -->|yes| SUM["Add to running total"]
    WHEN -->|no| FUT["Add to sorted future bucket"]
    SUM --> SAVE["Replace/store fact<br/>increment DetailVersion"]
    FUT --> SAVE
    SAVE --> DIRTY["Mark Target dirty"]
```

### Worked timeline — why pending buckets exist

Synthetic parent quantity 1,000. Schedule S1: 500 at 10:00:05; S2: 500 at 10:00:10. Child W1: 300 generated at 10:00:06, visible at 10:00:07.

```mermaid
sequenceDiagram
    participant Clock as Source AsOf
    participant T as MonitoredTarget
    participant P as Future buckets
    participant R as Running totals
    Clock->>T: 10:00:00 — observe S1 and S2
    T->>P: 05→500, 10→500
    Note over R: Expected 0, generated 0
    Clock->>T: 10:00:05
    T->>P: Drain due S1
    T->>R: Expected +500
    Clock->>T: 10:00:07 — W1 becomes visible
    T->>R: Generated +300 (effective 06)
    Clock->>T: 10:00:10
    T->>P: Drain S2
    T->>R: Expected +500
    Note over R: Expected 1000, generated 300
```

If W1 is subsequently corrected to 400, subtract 300 and add 400 rather than adding both records. Historical/ad hoc queries fall back to summing observed records with effective time <= requested time; they are not a persisted bitemporal history.

### Dirty-target selection

A dirty Target has changed facts, a new comparable quote, a crossed expected/generated boundary, or a quote/reference eligibility change. Duplicate facts do not themselves make it dirty. Every poll still walks all Targets to advance effective time; this is not yet a global due-time queue.

Source: [backend/src/Domain/Monitoring/MonitoringState.cs](https://github.com/suss-jan/real-time-monitor/blob/3930171099df9dd02fab07dc8b3bee2295ccfa40/backend/src/Domain/Monitoring/MonitoringState.cs), [backend/src/Domain/Monitoring/MonitoredTarget.cs](https://github.com/suss-jan/real-time-monitor/blob/3930171099df9dd02fab07dc8b3bee2295ccfa40/backend/src/Domain/Monitoring/MonitoredTarget.cs).

## 6. Read-model cache

The domain cache is mutable under one application writer lock; HTTP and publication use a separate published read model.

```mermaid
flowchart TD
    B["SourceBatch"] --> L["lock (_gate)"]
    L --> A["MonitoringState.Apply"]
    A --> D["Dirty IDs"]
    D --> E["Evaluate rules<br/>update AlertLifecycle"]
    E --> R["Project TargetSummary"]
    E --> V{"DetailVersion changed?"}
    V -->|yes| DT["Rebuild sorted TargetDetail"]
    V -->|no| RE["Reuse prior detail"]
    R --> M["_rows / _details / _alertRows<br/>DTO dictionaries"]
    DT --> M
    RE --> M
    M --> S["Snapshot envelope<br/>new revision, consistent collections"]
    M --> DELTA["DeltaBatch<br/>changed summaries, replacement details,<br/>alert changes + full dashboard"]
    S --> HTTP["Volatile.Write → HTTP readers"]
    DELTA --> QUEUE["PublicationBuffer"]
```

| Cache / field | Purpose |
|---|---|
| _state / _alerts | Domain facts and latest alert lifecycle |
| _rows / _details / _alertRows | Keyed projected DTOs, compare summaries before upserting |
| _detailVersions | Last projected detail version per Target |
| _snapshot | Immutable published read model, accessed via Volatile.Read |
| DeltaBatch | Changes, full dashboard, session/time/revision; removals currently empty |

```mermaid
flowchart LR
    H["Heartbeat: no facts or<br/>rule values change"] --> N["New snapshot envelope<br/>revision +1"]
    N --> R["Reuse Orders"]
    N --> D["Reuse Details"]
    N --> A["Reuse Alerts"]
    N --> P["Reuse Dashboard"]
    C["One Target changes"] --> N2["New snapshot envelope"]
    N2 --> R2["New read-only Orders list<br/>copies existing DTO references"]
    N2 --> D2["Details rebuilt only if<br/>DetailVersion changes"]
    N2 --> A2["Alerts reused unless changed"]
    N2 --> P2["Dashboard recalculated<br/>if rows or coverage changed"]
```

Readers see a consistent revision, not partially mutated dictionaries. A changed detail carries the complete child/schedule history for that Target, not a child-level delta. Dashboard aggregates rescan all summaries when needed. New session clears domain state, projections, alert state and revision. Backend restart reloads source; previous alert history/opening times are not persisted. Ownership and clock checks precede mutation, but arbitrary exceptions do not guarantee full transactional rollback of in-memory state.

Source: [backend/src/Application/Services/AlgoMonitoringService.cs](https://github.com/suss-jan/real-time-monitor/blob/3930171099df9dd02fab07dc8b3bee2295ccfa40/backend/src/Application/Services/AlgoMonitoringService.cs), [backend/src/Application/Services/ReadModelProjector.cs](https://github.com/suss-jan/real-time-monitor/blob/3930171099df9dd02fab07dc8b3bee2295ccfa40/backend/src/Application/Services/ReadModelProjector.cs), [backend/src/Application/DTOs/MonitoringDtos.cs](https://github.com/suss-jan/real-time-monitor/blob/3930171099df9dd02fab07dc8b3bee2295ccfa40/backend/src/Application/DTOs/MonitoringDtos.cs).

## 7. Rules and alert lifecycle

### Schedule shortfall

```text
Expected(t)  = sum(expected_qty where expected_at <= t)
Generated(t) = sum(quantity where generated_at <= t)
Shortfall pp = 100 × (Expected − Generated) / Target qty
Breach       = Shortfall pp >= ShortfallThresholdPp (default 10)
```

```mermaid
flowchart TD
    A["Evaluate Target at source AsOf"] --> B{"Terminal parent?"}
    B -->|yes| NA["NotApplicable"]
    B -->|no| C{"Positive parent, schedules present,<br/>metadata absent or Working?"}
    C -->|no| U["Unavailable"]
    C -->|yes| D{"Any due expected quantity?"}
    D -->|no| NA
    D -->|yes| E["Calculate shortfall pp"]
    E --> F{"Shortfall >= threshold?"}
    F -->|yes| BREACH["Breached"]
    F -->|no| HEALTHY["Healthy"]
```

Example for Target quantity 10,000:

| Source time | Expected | Generated | Shortfall / outcome |
|---|---:|---:|---|
| 10:00:04 | 0 | 0 | Not applicable |
| 10:00:05 | 2,000 | 500 | 15 pp → late |
| 10:00:08 | 2,000 | 2,000 | 0 pp → healthy |

Gross generation is not clamped to parent quantity and does not represent release, exchange acknowledgement or fills. Negative shortfall means ahead of the schedule.

### Price rule

Requires Working metadata, positive valid reference and current quote, matching symbol/market/currency, valid side and effective timestamps; quote age <= 300 seconds. No metadata or terminal parent → NotApplicable; other missing or invalid required inputs → Unavailable.

Signed move = 100 × (quote − reference) / reference. Adverse = signed for Buy, negative signed for Sell. Default AdverseOnly=false uses absolute signed move; breach at >= 2%.

### Alert transitions

```mermaid
stateDiagram-v2
    [*] --> NoAlert
    NoAlert --> Open: Breached
    Open --> Open: Breached / changed value
    Open --> Open: Unavailable / retain evidence
    Open --> Cleared: Healthy / Recovered
    Open --> Cleared: NotApplicable / NoLongerApplicable
    Cleared --> Open: Breached again
    Cleared --> Cleared: Unavailable or healthy
```

Stable alert ID = TargetId + ":" + rule key. One latest record per Target/rule; no historical ledger. Unavailable is never recovery.

```mermaid
flowchart TD
    A["MonitoringAssessment"] --> S{"Schedule breached?"}
    S -->|yes| L["Late"]
    S -->|no| P{"Price breached?"}
    P -->|yes| R["At risk"]
    P -->|no| U{"Required input unavailable<br/>or open alert remains?"}
    U -->|yes| N["Not evaluated"]
    U -->|no| H{"At least one healthy rule?"}
    H -->|yes| O["On track"]
    H -->|no| N
```

Source: [backend/src/Domain/Alerts/ScheduleShortfallRule.cs](https://github.com/suss-jan/real-time-monitor/blob/3930171099df9dd02fab07dc8b3bee2295ccfa40/backend/src/Domain/Alerts/ScheduleShortfallRule.cs), [backend/src/Domain/Alerts/PriceRule.cs](https://github.com/suss-jan/real-time-monitor/blob/3930171099df9dd02fab07dc8b3bee2295ccfa40/backend/src/Domain/Alerts/PriceRule.cs), [backend/src/Domain/Alerts/AlertLifecycle.cs](https://github.com/suss-jan/real-time-monitor/blob/3930171099df9dd02fab07dc8b3bee2295ccfa40/backend/src/Domain/Alerts/AlertLifecycle.cs), [backend/src/Domain/Monitoring/MonitoringAssessment.cs](https://github.com/suss-jan/real-time-monitor/blob/3930171099df9dd02fab07dc8b3bee2295ccfa40/backend/src/Domain/Monitoring/MonitoringAssessment.cs).

## 8. Dashboard metrics

```mermaid
flowchart TD
    FACT["Parent + observed children + schedule"] --> G["Gross generated quantity<br/>Expected due quantity"]
    META["Optional lifecycle + price metadata"] --> A["Actual active and valuation<br/>when authoritative inputs available"]
    G --> P["Pending generation<br/>generated < parent qty<br/>exclude known terminal"]
    G --> R["Monitoring rules"]
    META --> R
    R --> S["Monitoring status + alert count"]
    P --> D["ReadModelProjector.Dashboard"]
    A --> D
    S --> D
    D --> UI["React displays backend values<br/>null = unavailable"]
```

| Metric | Exact meaning / reason for blank |
|---|---|
| Total orders | Number of projected parents in current session; not children |
| Active | Count ParentStatus == Working, only when every row has lifecycle data; otherwise null |
| Pending generation | Count gross generated < parent qty excluding known Filled, Cancelled, Rejected, Expired. UI fallback when active unavailable; not actual active or unfilled orders |
| Open notional USD | Always null in current implementation |
| Total notional USD | Sum only if every parent has USD current-price × quantity; no FX or fill inference |
| Late | Number of summaries with Late status |
| At risk | Number with At risk status if enriched coverage observed, otherwise null; a Late order can have price alert too |
| Open alerts | Sum openAlertCount; may exceed Late + At risk |
| Evaluated | Count status other than Not evaluated |
| On-track rate | 100 × On track count / Evaluated; null if none evaluated |
| Market/strategy summary | Group rows by market/strategy; total, late, risk, open alerts. Base group risk currently zero while KPI is null — known inconsistency |

Worked base-mode reconciliation: total 557, evaluated 547, late 251 → 296 on track, 10 not evaluated, 296/547 = 54.1%. When price monitoring is enabled, count On track directly rather than assuming all non-late evaluated orders are healthy.

Base mode lacks optional metadata. Enriched coverage is sticky once any metadata is observed, not proof every parent has valid metadata/quotes. Continuous simulator optional metadata creates Working parents but does not simulate full lifecycle transitions. Do not interpret pending generation as actual active status.

Source: [backend/src/Application/Services/ReadModelProjector.cs](https://github.com/suss-jan/real-time-monitor/blob/3930171099df9dd02fab07dc8b3bee2295ccfa40/backend/src/Application/Services/ReadModelProjector.cs), [frontend/src/features/dashboard/DashboardPage.tsx](https://github.com/suss-jan/real-time-monitor/blob/3930171099df9dd02fab07dc8b3bee2295ccfa40/frontend/src/features/dashboard/DashboardPage.tsx).

## 9. Publication and frontend

```mermaid
sequenceDiagram
    participant E as AlgoMonitoringService
    participant Q as PublicationBuffer
    participant P as PublicationWorker
    participant H as SignalR hub
    participant T as LiveTransport
    participant S as MonitoringStore
    T->>H: Subscribe before requesting snapshot
    T->>E: HTTP GET snapshot (via controller)
    E-->>T: Snapshot session + revision n
    T-->>S: Replace snapshot and maps
    E->>Q: Delta n+1
    Q->>P: FIFO
    P->>H: Broadcast MonitoringDelta
    H-->>T: Delta n+1
    T-->>S: Apply contiguous revision
    Note over S: AG Grid transactions / selected React slices
    H-->>T: Delta n+3
    T-->>S: Revision gap
    S->>T: Request resync
    T->>E: GET latest snapshot
    E-->>S: Replace current view
```

| Endpoint | Result |
|---|---|
| GET /api/monitoring/snapshot | Published orders, details, alerts, dashboard; 503 if not ready |
| GET /api/monitoring/orders/{targetId} | Cached detail lookup; 404 if missing, 503 if not ready |
| GET /health/ready | 200 if successful apply within 5 seconds; poll success does not prove source clock freshness |
| /hubs/monitoring | SignalR MonitoringDelta event |

PublicationBuffer is a bounded Channel with capacity 64, one reader/writer, FIFO, wait on full. PublicationWorker sends to all clients, 500 ms cancellation timeout, retries once, logs/counts persistent failure. Backpressure may slow ingestion. No durable delivery guarantee: snapshot restores latest state, not missed historical alert transitions.

```mermaid
flowchart TD
    D["Incoming delta"] --> B{"Buffering during resync?"}
    B -->|yes| BUF["Buffer (max 1024)"]
    B -->|no| SESSION{"Same session?"}
    SESSION -->|no| RESET["Request HTTP snapshot"]
    SESSION -->|yes| OLD{"Revision <= current?"}
    OLD -->|yes| IGNORE["Ignore duplicate/old"]
    OLD -->|no| NEXT{"Next revision and feed live?"}
    NEXT -->|no| RESET
    NEXT -->|yes| MAP["Update rows/details Maps<br/>merge alerts by AlertId"]
    MAP --> VIEW["StoreView snapshot"]
    MAP --> GRID["Row changes<br/>AG Grid applyTransactionAsync"]
    VIEW --> REACT["useSyncExternalStore<br/>selected React slices"]
    RESET --> REPLACE["Replace maps and replay buffered deltas"]
    REPLACE --> VIEW
```

LiveTransport validates envelope, reconnects, and has 3-second heartbeat watchdog. OrdersPage stable getRowId uses TargetId; async transaction wait 25 ms. Live sort freeze affects update-driven model refresh, not necessarily inserts/removals. Detail modal reads detail already in the browser snapshot; it does not query SQLite. ScheduleChart displays cumulative planned points and generated children through as-of. Vite proxies API and hub to localhost:5080.

Source: [backend/src/Application/Services/PublicationBuffer.cs](https://github.com/suss-jan/real-time-monitor/blob/3930171099df9dd02fab07dc8b3bee2295ccfa40/backend/src/Application/Services/PublicationBuffer.cs), [backend/src/Api/Workers/PublicationWorker.cs](https://github.com/suss-jan/real-time-monitor/blob/3930171099df9dd02fab07dc8b3bee2295ccfa40/backend/src/Api/Workers/PublicationWorker.cs), [backend/src/Api/Controllers/MonitoringController.cs](https://github.com/suss-jan/real-time-monitor/blob/3930171099df9dd02fab07dc8b3bee2295ccfa40/backend/src/Api/Controllers/MonitoringController.cs), [frontend/src/shared/realtime/liveTransport.ts](https://github.com/suss-jan/real-time-monitor/blob/3930171099df9dd02fab07dc8b3bee2295ccfa40/frontend/src/shared/realtime/liveTransport.ts), [frontend/src/stores/monitoringStore.ts](https://github.com/suss-jan/real-time-monitor/blob/3930171099df9dd02fab07dc8b3bee2295ccfa40/frontend/src/stores/monitoringStore.ts), [frontend/src/features/orders/OrdersPage.tsx](https://github.com/suss-jan/real-time-monitor/blob/3930171099df9dd02fab07dc8b3bee2295ccfa40/frontend/src/features/orders/OrdersPage.tsx), [frontend/src/features/orders/OrderDetailModal.tsx](https://github.com/suss-jan/real-time-monitor/blob/3930171099df9dd02fab07dc8b3bee2295ccfa40/frontend/src/features/orders/OrderDetailModal.tsx).

## 10. Debugging playbook

Find the **first boundary where the value becomes wrong**. Do not change several layers at once.

```mermaid
flowchart TD
    START["Unexpected dashboard value"] --> HTTP{"HTTP snapshot correct?"}
    HTTP -->|yes| UI["Inspect SignalR revision, store and UI rendering"]
    HTTP -->|no| DB{"Source facts correct<br/>at same source AsOf?"}
    DB -->|no| GEN["Inspect generator/config/DB clock<br/>and achieved generation rate"]
    DB -->|yes| READ{"Accepted SourceBatch complete?"}
    READ -->|no| SRC["Inspect SqliteSource offsets<br/>session and reconciliation"]
    READ -->|yes| CACHE{"Cached quantities correct?"}
    CACHE -->|no| STATE["Inspect IDs, dirty set,<br/>pending buckets and corrections"]
    CACHE -->|yes| RULE{"Rule outcome correct?"}
    RULE -->|no| ELIG["Inspect eligibility, threshold and times"]
    RULE -->|yes| PROJ["Inspect ReadModelProjector<br/>and dashboard grouping"]
```

| Symptom | First check | Likely owner |
|---|---|---|
| App cannot start | Logs, free ports, paths, dependencies | run.py / Program.cs |
| Waiting for data or HTTP 503 | demo.db exists, source_clock, backend log | SqliteSource / IngestionWorker |
| Live but numbers frozen | Compare sourceAsOf and revision across snapshots | generator / ingestion / queue |
| Counts wrong | DB rows vs snapshot for same source cut | source adapter / domain |
| Expected/generated wrong | Effective times, duplicate IDs, corrections, pending buckets | MonitoredTarget |
| Many/all late | Demand vs budget, committed rate, omission/delay, threshold | generator / rule |
| Active blank | Metadata and parent_status; generationPending field available? | projection / UI |
| HTTP correct, UI wrong | Network snapshot/delta revisions, local frontend version | LiveTransport / store / page |
| Alerts never clear | Eligibility, unavailable vs healthy evidence | AlertLifecycle |

PowerShell:

```powershell
$base = "http://127.0.0.1:5080"
Invoke-WebRequest "$base/health/ready"
$s = Invoke-RestMethod "$base/api/monitoring/snapshot"
$s | Select-Object sessionId,revision,sourceAsOf,coverage
$s.dashboard | Format-List
$s.orders | Group-Object monitoringStatus
$s.alerts | Group-Object ruleId,state
```

Repeat after a few seconds. A static sourceAsOf with advancing revision can mean the writer has stopped but polling still succeeds. Static revision may mean ingestion failure or queue backpressure. Check logs before resetting. For manually copied frontend files, restart Vite and refresh browser after replacement. Confirm the actual YAML (SIMULATOR_CONFIG override) and backend database path (legacy override): correct-looking data from the wrong DB is still wrong.

## 11. Trace one Target

```mermaid
flowchart LR
    DB["SQLite<br/>Target + child + schedule"] --> B["SourceBatch"]
    B --> M["MonitoredTarget<br/>expected / generated"]
    M --> R["Rule outcome"]
    R --> DTO["TargetSummary<br/>shortfall / status"]
    DTO --> API["HTTP snapshot"]
    API --> UI["Dashboard / detail modal"]
```

### A. Capture the server view

```powershell
$s = Invoke-RestMethod "$base/api/monitoring/snapshot"
$id = "DEMO-T-000000"
$s.orders | Where-Object targetId -eq $id | Format-List
$s.details | Where-Object targetId -eq $id
$s.alerts | Where-Object targetId -eq $id
$s.sourceAsOf
```

### B. Independently calculate quantities

Use approved SQLite tooling in read-only mode against the independent synthetic `demo.db` (e.g. `sqlite3 -readonly demo.db`). Replace the example timestamp with the exact snapshot's UTC sourceAsOf and use the same Target ID.

```sql
SELECT * FROM source_clock;
SELECT target_id, qty FROM target
WHERE target_id = 'DEMO-T-000000';

SELECT COALESCE(SUM(expected_qty),0) AS due
FROM expected_schedule
WHERE target_id = 'DEMO-T-000000'
  AND expected_at <= '2030-01-02T10:00:05.000Z';

SELECT COALESCE(SUM(quantity),0) AS generated
FROM work_order
WHERE target_id = 'DEMO-T-000000'
  AND generated_at <= '2030-01-02T10:00:05.000Z'
  AND available_at <= '2030-01-02T10:00:05.000Z';
```

Compare the formula in section 7. available_at is approximate visibility, not exact commit time. In-place corrections cannot be reconstructed historically from current source rows; for precise comparisons use a fixed fixture or inspect the actual accepted batch. Avoid comparing two moving time windows.

### C. Debugger checkpoints

| Breakpoint | Inspect |
|---|---|
| SqliteSource.ReadCore | Session, offsets, batch rows |
| IngestionWorker | Accepted cursor, full vs incremental read |
| MonitoringState.Apply | Ownership, dirty IDs, clock |
| MonitoredTarget.AdvanceTo / Observe | Running totals, future buckets, old/new record |
| ScheduleShortfallRule.Evaluate | Expected, generated, shortfall, outcome |
| ReadModelProjector.Target / Dashboard | Projected values, count and grouping |
| MonitoringStore.apply | Session, revision, row/detail maps |
| DashboardPage / OrderDetailModal | Selected data and formatting |

## 12. Performance and engineering limits

```sh
uv run --locked python run.py benchmark smoke
uv run --locked python run.py benchmark standard
uv run --locked python run.py microbenchmark
```

Separate synthetic benchmark profiles and isolated databases under benchmark-results/. BenchmarkDotNet covers cached vs full summation and application work. Real SignalR clients measure first receipt of committed child IDs; optional browser probe measures visible new parent DOM rows, not actual paint or alert delivery.

| Comparable smoke measurement | Original overlap | Append cursor |
|---|---:|---:|
| Committed children / clients | 320 / 2 | 320 / 2 |
| Source facts retrieved | 69,483 | 584 |
| Query P95 | 2.277 ms | 0.398 ms |
| Apply P95 | 0.613 ms | 0.219 ms |
| Worst client P99 receipt | 105 ms | 94 ms |
| Missing children / revision gaps | 0 / 0 | 0 / 0 |

```mermaid
flowchart LR
    OLD["Original overlap<br/>69,483 facts"] -->|"replace event-time overlap<br/>with independent append cursors"| NEW["584 facts<br/>320 children + 24 parents + 240 schedules"]
    NEW --> CHECK["Zero missing children<br/>zero revision gaps"]
```

99.16% fewer retrieved facts in this measured window, without full reconciliation during the window. Counts include parents/schedules; not a pure duplicate ratio. Different CI hosts and poll phases: no causal latency speedup or production capacity guarantee. Evidence: [performance decision log](https://github.com/suss-jan/real-time-monitor/blob/3930171099df9dd02fab07dc8b3bee2295ccfa40/docs/performance/PERFORMANCE.md), [baseline report](https://github.com/suss-jan/real-time-monitor/blob/3930171099df9dd02fab07dc8b3bee2295ccfa40/docs/performance/results/001-overlap-smoke.json), [incremental report](https://github.com/suss-jan/real-time-monitor/blob/3930171099df9dd02fab07dc8b3bee2295ccfa40/docs/performance/results/003-incremental-smoke.json).

### Remaining bottlenecks and limitations

| Concern | Current design / next verification |
|---|---|
| Clock advancement | Scans all Targets each poll; measure growing session size |
| Reconciliation | Full read every 30 s; measure cost separately |
| Read model | Changed arrays copy references; dashboard rescans rows |
| Payload | Changed details send full Target history to every connected client |
| Cache retention | Session-scoped in-memory state grows; no eviction strategy |
| Reliability | Bounded in-memory queue; no durable alert ledger, no guaranteed historical delivery |
| Source integration | No verified external connector, lifecycle or fill model |
| Production deployment | Authentication, authorization and deployment design remain open |
| Performance | Higher input/cache/client levels and slow consumers require testing |

### Verification map

```mermaid
flowchart LR
    M["Runtime source check<br/>manifest"] --> C["Compile / lint / types"]
    C --> U["Domain tests<br/>quantity and alerts"]
    U --> I["Integration tests<br/>SQLite and publication"]
    I --> E["Live browser tests"]
    E --> B["Benchmarks<br/>throughput, latency, allocations"]
```

Relevant backend tests: MonitoringTests, MonitoringRuleTests, CacheConsistencyTests, GenerationPendingTests, AlertLifecycleTests, SqliteSourceTests and PublicationWorkerTests. Simulator tests: test_load.py and deterministic generator tests. Frontend: monitoring.test.ts and live Playwright tests. The manifest checks source consistency, not business behaviour or the version of the binary already running.

---

**Maintenance rule:** update this handbook when data acquisition, cache structure, rule semantics, transport contract or deployment behavior changes. Pin the application commit and distinguish as-built behavior from planned changes. This file lives on the documentation branch only.
