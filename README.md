# Real-time Monitor · snapshot review

Standalone educational example with fictional orders. This branch starts from main.
It has its own HTTP contract and layout. Keep it separate from integrated-testing.
No source database, credentials or private integrations are included.

## Review map

| Status | Files | What to review |
| --- | --- | --- |
| Reference | [IngestionOptions](backend/AlgoMonitor/Configuration/IngestionOptions.cs), [Program](backend/AlgoMonitor/Program.cs) | One nested settings object, registered directly at startup |
| Reference | [Polling service](backend/AlgoMonitor/Services/OrderPollingService.cs), [schedule](backend/AlgoMonitor/Services/ReconciliationSchedule.cs) | Sequential reads, daily replacement, five-second retry for handled reconciliation errors |
| Compare manually | [Coordinator](backend/AlgoMonitor/Application/PollingCoordinator.cs), [store](backend/AlgoMonitor/Application/OrderStore.cs), [source](backend/AlgoMonitor/Application/Ports/IOrderSource.cs) | Reconstructed signatures, cursor advancement, ordering and single-writer assumptions |
| Compare manually | [Adapter](backend/AlgoMonitor/Infrastructure/Adapters/SqliteOrderAdapter.cs), [models](backend/AlgoMonitor/Domain/OrderModels.cs) | Integer sequence, ISO date, milliseconds since midnight, composite key and empty state |
| Reference | [Tests](backend/AlgoMonitor.Tests), [React](frontend/src), [simulator](simulator) | REST snapshots and SignalR updates |
| Supply locally | data/simulator.db, local environment settings | Use fictional data only. Keep local files outside Git. |

## Run locally

Requires .NET 10 SDK and Node 22.12+ or 24. From the root run
`dotnet test backend/AlgoMonitor.slnx`. The tests create temporary databases.

For a browser demo run `cd simulator && uv run simulator normal` in a separate terminal. See the [control panel guide](simulator/README.md).

Alternatively, create a fresh data/simulator.db in a local data directory.
Use an SQLite editor to execute this example once in that empty file.

```sql
CREATE TABLE target_state (
    seq INTEGER PRIMARY KEY, date TEXT NOT NULL, time INTEGER NOT NULL,
    id_server INTEGER NOT NULL, id_target INTEGER NOT NULL, state TEXT
);
INSERT INTO target_state(date,time,id_server,id_target,state) VALUES
('2026-12-16',34200000,1,1001,'New'),
('2026-12-16',34201000,1,1001,'Filled'),
('2026-12-16',34202000,1,1002,'Working');
```

In Git Bash from the root run
`DOTNET_ENVIRONMENT=Development dotnet run --project backend/AlgoMonitor --no-launch-profile --urls http://127.0.0.1:5000`.
In a second terminal run `cd frontend && npm ci && npm test && npm run build && npm run dev`.
Open the Vite URL. GET /api/orders returns two orders for the manual SQL fixture.

## Limits

Use only on localhost. The API has no authentication. The sample 05:00 Hong Kong schedule assumes daily cleanup finishes earlier.
A null cursor requires a complete snapshot. Unexpected resets can leave stale rows until reconciliation.
Ordinary polling exceptions propagate. Refresh reads the current store. It cannot force a source reload.
