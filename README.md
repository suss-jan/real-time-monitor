# Real-time Monitor

A local demo that shows orders updating live in the browser. All data is fictional.

## How it works

```
simulator  ->  SQLite file  ->  backend  ->  browser
(Python)       (data/)          (.NET)       (React)
```

1. The **simulator** writes order events to a table called `target_state`.
2. The **backend** reads new events every half second and keeps the latest state of each order in memory.
3. The **browser** loads all orders once, then receives only the changes.

## Run it

You need Python 3.11+, uv, the .NET 10 SDK, and Node 22.12+ or 24.

```bash
python run_monitor.py        # start everything, Ctrl+C to stop
python run_monitor.py test   # run the Python, .NET and frontend tests, then build the frontend
```

Then:

1. Open the simulator at http://127.0.0.1:8088, choose **Trading session** and press **Run scenario**.
2. Watch the orders at http://127.0.0.1:5173. An empty database ends with 120 orders: 60 Filled and 60 Working.

Runs add to `data/studio.db`. To start clean, stop everything and move that file, and any `studio.db-*` files beside it, elsewhere.

## Where things are

| Folder | What it does | Start reading at |
| --- | --- | --- |
| `simulator/studio` | Simulator page opened by `run_monitor.py` | [panel.py](simulator/studio/panel.py) for the page, [engine.py](simulator/studio/engine.py) for the data |
| `simulator/src` | Older simulator: command line and its own page. The browser tests still use it | [main.py](simulator/src/simulator/main.py) |
| `backend/AlgoMonitor` | Reads events, stores orders, sends updates | [OrderPollingService.cs](backend/AlgoMonitor/Services/OrderPollingService.cs) |
| `backend/KdbPreview` | Experimental KDB reader, never tested against a real KDB | [its README](backend/KdbPreview/README.md) |
| `frontend/src` | Order screen | [OrderBlotter.tsx](frontend/src/features/orders/OrderBlotter.tsx) |

One update passes through these backend files in order:
[SqliteOrderAdapter](backend/AlgoMonitor/Infrastructure/Adapters/SqliteOrderAdapter.cs) reads it,
[PollingCoordinator](backend/AlgoMonitor/Application/PollingCoordinator.cs) remembers how far it has read,
[OrderStore](backend/AlgoMonitor/Application/OrderStore.cs) keeps the latest state, and
[OrderPublisher](backend/AlgoMonitor/Api/OrderPublisher.cs) sends it to the browser.
[liveOrders.ts](frontend/src/infrastructure/liveOrders.ts) receives it.

## More detail

- [Known problems and planned work](docs/known-problems.md)
- [How live updates work](docs/live-updates.md)
- [Simulator guide](simulator/README.md) and [frontend guide](frontend/README.md)

## Limits

Use it only on your own computer. The API has no login.
