# Backend comparison — architecture and UML

As-built reference for the paired benchmark: [source @ aac96af](https://github.com/suss-jan/real-time-monitor/tree/aac96af215da0d07a1cdb6de6106c3c627038598). Class names are taken from the implementation; diagrams omit unrelated members for readability. Python module-level functions are not represented as invented service classes.

## Shared source generation and replay

Both backends use **one common deterministic fixture per profile**, not independently generated random streams.

```mermaid
flowchart TD
    C["Profile + YAML defaults<br/>fixed seed 42"] --> F["compare.py fixture()"]
    F --> SIM["Simulation.tick() in memory<br/>100 ms synthetic clock"]
    SIM --> SCH["Scheduler.create_targets()<br/>10 points / Target<br/>200 ms interval"]
    SCH --> P["Split point into 2 positive children<br/>0% omission, 10% late up to 500 ms"]
    P --> H["Pending eligibility heap<br/>due time, sequence, Child"]
    H -->|"generate within cap"| V["Visibility heap<br/>0–100 ms delay"]
    V -->|"collect_visible"| DB[("In-memory SQLite<br/>Target, Schedule, WorkOrder, clock")]
    DB --> B["Extract append batches once<br/>rowid offsets, original timestamps"]
    DB --> G["Independent final SQL oracle"]
    B --> D1["Replay trial A<br/>fresh SQLite WAL"]
    B --> D2["Replay trial B<br/>fresh SQLite WAL"]
    D1 --> NET[".NET service"]
    D2 --> PY["Python service"]
    NET --> CHECK["Two clients + final HTTP snapshot"]
    PY --> CHECK
    G --> CHECK
```

### Generator UML class model

```mermaid
classDiagram
    class Config {
        database
        simulation
        targets
        schedule
        workorders
        market_data
        logging
    }
    class Simulation {
        config
        conn
        session
        generated
        committed
        requested
        +tick(elapsed, previous, now, initial)
        +finish()
    }
    class Scheduler {
        random
        pending
        visible
        target_count
        sequence
        omitted
        +create_targets(count, elapsed, now)
        +generate(budget, elapsed, now)
        +collect_visible(elapsed, now)
    }
    class Child {
        id
        target
        schedule
        quantity
        price
    }
    Simulation --> Config : reads
    Simulation *-- Scheduler : owns
    Scheduler --> Config : reads
    Scheduler o-- "0..*" Child : queued
```

### Generation parameters — benchmark versus normal demonstration

| Parameter | Smoke | Standard | Stress | Normal simulator default |
|---|---:|---:|---:|---:|
| Initial Targets | 30 | 200 | 400 | 10 |
| New Targets/sec | 3 | 15 | 40 | 5 |
| New Targets/min equivalent | 180 | 900 | 2,400 | 300 |
| Schedule points / Target | 10 | 10 | 10 | 10 |
| Schedule interval | 200 ms | 200 ms | 200 ms | 1,000 ms |
| Children / point | 2 | 2 | 2 | 2 |
| Expected scheduled child opportunities/s (after omissions) | 60 | 300 | 800 | 98 |
| Generation cap /sec | 40 | 200 | 600 | 150 |
| Generation cap /min equivalent | 2,400 | 12,000 | 36,000 | 9,000 |
| Late probability | 10% | 10% | 10% | 10% |
| Max lateness | 500 ms | 500 ms | 500 ms | 3,000 ms |
| Early deviation max | 0 | 0 | 0 | 100 ms |
| Missing probability | 0% | 0% | 0% | 2% |
| Visibility delay | 0–100 ms | 0–100 ms | 0–100 ms | 0–100 ms |
| Market data | Off | Off | Off | Off |

The steady-state scheduled demand is above the cap in all three benchmark profiles, plus an initial burst. This intentionally exercises alert processing under generation backlog; a configured delay is separate from budget-induced delay. Expected schedules are per-point quantity, not cumulative. Child quantities sum to each point before omission. Generation is not market release, execution or fill.

```mermaid
sequenceDiagram
    participant F as compare.py fixture
    participant S as Simulation
    participant H as Scheduler
    participant DB as In-memory SQLite
    F->>S: tick(elapsed, previous, now)
    S->>H: create_targets(paced count)
    H-->>S: Parent and schedule tuples
    S->>H: generate(integer batch budget)
    H->>H: Pop eligible children; push visibility heap
    S->>H: collect_visible(elapsed, now)
    H-->>S: Visible WorkOrder tuples
    S->>DB: Insert facts + update source clock atomically
    F->>DB: Read newly appended rows
    DB-->>F: Batch for deterministic replay
    Note over F,DB: Repeat offline before either backend starts
    F->>DB: Calculate final golden quantities / statuses
```

Replay uses real monotonic pacing and a synthetic business clock. The receipt timer starts **before** each replay SQLite write, so it includes commit overhead. The simulator is not included in measured backend RSS/CPU. [generator.py](https://github.com/suss-jan/real-time-monitor/blob/aac96af215da0d07a1cdb6de6106c3c627038598/data-generator/generator.py) · [scheduler.py](https://github.com/suss-jan/real-time-monitor/blob/aac96af215da0d07a1cdb6de6106c3c627038598/data-generator/scheduler.py) · [compare.py](https://github.com/suss-jan/real-time-monitor/blob/aac96af215da0d07a1cdb6de6106c3c627038598/experiments/python-backend/compare.py).

## .NET implementation — UML class diagram

```mermaid
classDiagram
    class IngestionWorker {
        ExecuteAsync()
    }
    class ISourceReader {
        <<interface>>
        +Read(cursor, reconcile)
    }
    class SqliteSource {
        connection
        +Read(cursor, reconcile)
    }
    class IMonitoringIngestion {
        <<interface>>
        +Apply(batch)
    }
    class IMonitoringQueries {
        <<interface>>
        +GetSnapshot()
    }
    class AlgoMonitoringService {
        _gate
        _rows
        _details
        _alertRows
        _detailVersions
        _snapshot
        +Apply(batch)
        +GetSnapshot()
    }
    class MonitoringState {
        _targets
        _childOwners
        _scheduleOwners
        _quotes
        _instrumentTargets
        +Apply(batch, quoteMaxAge)
        +Get(id)
        +GetQuote(target)
    }
    class MonitoredTarget {
        Parent
        Metadata
        _schedules
        _workOrders
        _expected
        _generated
        _pendingExpected
        _pendingGenerated
        DetailVersion
        +ExpectedQuantityAt(asOf)
        +GeneratedQuantityAt(asOf)
        Observe(record)
        AdvanceTo(asOf)
    }
    class ScheduleShortfallRule {
        +Evaluate(state, asOf, settings)
    }
    class PriceRule {
        +Evaluate(state, quote, asOf, settings)
    }
    class AlertLifecycle {
        _byTarget
        +Observe(targetId, observation, now)
        +CountOpen(targetId)
    }
    class ReadModelProjector {
        +Target(state, schedule, price, openCount)
        +Detail(state)
        +Alert(alert)
        +Dashboard(rows, enriched)
    }
    class PublicationBuffer {
        Channel~DeltaBatch~
        +EnqueueAsync(delta)
        +ReadAllAsync()
    }
    class PublicationWorker {
        ExecuteAsync()
    }
    class IUpdatePublisher {
        <<interface>>
        +PublishAsync(delta)
    }
    class SignalRPublisher {
        +PublishAsync(delta)
    }
    class MonitoringController {
        +Snapshot()
        +Detail(targetId)
    }
    IngestionWorker --> ISourceReader
    SqliteSource ..|> ISourceReader
    IngestionWorker --> IMonitoringIngestion
    AlgoMonitoringService ..|> IMonitoringIngestion
    AlgoMonitoringService ..|> IMonitoringQueries
    AlgoMonitoringService *-- MonitoringState
    MonitoringState *-- "0..*" MonitoredTarget
    AlgoMonitoringService *-- AlertLifecycle
    AlgoMonitoringService ..> ScheduleShortfallRule
    AlgoMonitoringService ..> PriceRule
    AlgoMonitoringService ..> ReadModelProjector
    IngestionWorker --> PublicationBuffer
    PublicationWorker --> PublicationBuffer
    PublicationWorker --> IUpdatePublisher
    SignalRPublisher ..|> IUpdatePublisher
    MonitoringController --> IMonitoringQueries
```

```mermaid
sequenceDiagram
    participant W as IngestionWorker
    participant R as SqliteSource
    participant E as AlgoMonitoringService
    participant S as MonitoringState
    participant T as MonitoredTarget
    participant P as Rules / AlertLifecycle / Projector
    participant Q as PublicationBuffer
    participant U as PublicationWorker
    participant C as SignalR client
    W->>R: Read(cursor, reconcile)
    Note over R: Query + mapping timer
    R-->>W: SourceRead(batch, nextCursor)
    W->>E: Apply(batch)
    Note over E,P: State processing timer
    E->>S: Apply(batch)
    S->>T: Observe / AdvanceTo
    T-->>S: Changed quantities / detail version
    S-->>E: Dirty Target IDs
    loop Each dirty Target
        E->>P: Evaluate rules, observe alert, project DTOs
        P-->>E: Summary / detail / alert changes
    end
    E->>E: Build or reuse collections; publish snapshot
    E-->>W: DeltaBatch
    W->>W: Accept cursor
    W->>Q: EnqueueAsync(delta)
    Q-->>U: ReadAllAsync()
    U->>C: SignalRPublisher.PublishAsync
    Note over W: 100 ms delay after work
```

The controller reads the same singleton service via IMonitoringQueries; snapshot references are published with Volatile.Write. Mutable domain state is protected by one writer lock. Price-rule applicability and instrument indexing remain active code paths even with empty metadata/quote inputs. Queue capacity 64; send timeout 500 ms and one retry.

## Python implementation — UML class diagram

```mermaid
classDiagram
    class Source {
        db
        session
        offsets
        +read(full)
        +accept(session, offsets)
    }
    class Engine {
        session
        now
        revision
        targets
        owners
        sched_owners
        rows
        details
        alerts
        versions
        snapshot
        +reset(session)
        +apply(session, now, facts)
        +dashboard(rows)
    }
    class Target {
        parent
        schedules
        children
        expected
        generated
        version
        asof
        +observe(record, schedule)
        +advance(now)
    }
    class Quantity {
        total
        future
        heap
        +adjust(when, amount, now)
        +advance(now)
    }
    class app_py {
        <<module>>
        engine
        queue
        clients
        snapshot
        +process(source, full)
        +ingest(source)
        +publish()
        +lifespan(app)
        +ready()
        +get_snapshot()
        +get_detail(target_id)
        +updates(ws)
    }
    class asyncio_Queue {
        +put(delta)
        +get()
    }
    app_py --> Source : lifespan creates
    app_py --> Engine : singleton
    app_py --> asyncio_Queue : bounded 64
    Engine *-- "0..*" Target
    Target *-- "2" Quantity : expected and generated
```

The schedule rule, lifecycle and summary/detail projections are inside Engine.apply; they are not separate classes. Source records are tuples; Target and Quantity are dataclasses. Quantity keeps a dictionary of future amounts plus a min-heap of timestamps. Existing records are replaced by ID with old amount subtracted. Both implementations still advance all cached Targets each poll.

```mermaid
sequenceDiagram
    participant I as app.ingest coroutine
    participant P as app.process via to_thread
    participant S as Source
    participant E as Engine
    participant T as Target
    participant Q as Quantity
    participant B as asyncio.Queue
    participant W as app.publish coroutine
    participant C as WebSocket client
    I->>P: await to_thread(process, source, full)
    P->>S: read(full)
    Note over S: Query + mapping timer
    S-->>P: Session, clock, facts, offsets
    P->>E: apply(session, now, facts)
    Note over E,Q: State processing timer
    E->>T: observe(record), advance(now)
    T->>Q: adjust / advance
    Q-->>T: Updated totals
    T-->>E: Changed totals and version
    E->>E: Inline rule, alert lifecycle, projection, dashboard
    E-->>P: Delta; snapshot available
    P->>S: accept(session, offsets)
    P-->>I: Delta, snapshot, timings, row count
    I->>I: Replace published snapshot reference
    I->>B: await queue.put(delta)
    B-->>W: await queue.get()
    W->>W: json.dumps once per delta
    W->>C: Concurrent send_text with 500 ms timeout
    Note over I: 100 ms delay after work
```

The ASGI event loop handles HTTP and WebSocket connections; source reads and computation are offloaded to a worker thread by asyncio.to_thread, one ingestion iteration awaited at a time. This is not a parallel multi-writer engine. Failed sends close the connection; reconnect and resnapshot are required. No compatible React WebSocket adapter is implemented.

## Cross-stack mapping

| Responsibility | .NET | Python |
|---|---|---|
| Process startup / DI | Program.cs | app.py lifespan/module globals |
| Poll and accepted cursor | IngestionWorker + SourceCursor | ingest/process + Source offsets |
| Source | SqliteSource | Source |
| Session cache | MonitoringState | Engine.targets / owners |
| Target quantity | MonitoredTarget | Target + Quantity |
| Schedule rule | ScheduleShortfallRule | Engine.apply inline |
| Price rule | PriceRule | Absent |
| Alert state | AlertLifecycle | Engine.alerts / apply inline |
| Projection | ReadModelProjector | Engine.apply / dashboard |
| Snapshot and delta | AlgoMonitoringService, DTO records | Engine.snapshot / dicts |
| Buffer | PublicationBuffer | asyncio.Queue |
| Publisher | PublicationWorker + SignalRPublisher | publish() |
| HTTP | MonitoringController | FastAPI routes |
| Browser integration | LiveTransport / MonitoringStore | Absent; benchmark client only |

The two designs have equivalent high-level stages but not identical internal abstractions or supported features. This distinction matters for maintainability and resource comparison.

See the [metric definitions and measured charts](../performance/PYTHON_DOTNET_COMPARISON.md).
