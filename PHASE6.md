# Live updates

## 6.1 · OrderStore changes

Apply returns one change per order whose final state differs from its state before the batch. Previous is null for new orders. Current contains the final accepted state. Stale rows and duplicates produce no changes. Equal timestamps follow arrival order. Replace continues to rebuild the full snapshot.

Run `dotnet test backend/AlgoMonitor.Tests` from the repository root.

Both Apply overloads return the same change list format. The single-order overload delegates to the list overload. Replace and Apply share the single-order ApplyTo helper.

## Progress

- [x] 6.2 Each store has a unique instance ID. Version starts at zero and advances once per changed batch and on every replacement.
- [x] 6.3 GET /api/orders/snapshot returns instanceId, version and orders captured together. GET /api/orders retains its original array response.
- [x] 6.4 Development SignalR hub at /hubs/orders. Test the JSON handshake with dotnet test --filter OrdersHubTests.
- [x] 6.5 OrdersChanged carries instanceId, version and changed orders. OrdersReset carries instanceId and version. Reload the REST snapshot after reset. The sequential writer awaits publishing after committing the cursor. Delivery is best effort.
- [x] 6.6 Connect React and buffer updates during snapshot loading.
- [x] 6.7 AG Grid replaces snapshots and applies transactions by server and target ID. Run npm ci, npm test and npm run dev in frontend with the development backend listening on port 5000. Live indicates connection status only.
- [x] 6.8 Retry offline startup, dropped connections and snapshot failures. Keep stale rows visible and reload after reconnect. Configure delays in frontend/src/connectionConfig.ts. The last delay repeats until recovery.
- [x] 6.9 Every successful polling cycle must call PublishAsync, including null updates. Idle polls send OrdersHeartbeat at most once every five seconds. A newer version triggers snapshot recovery. After 15 seconds of silence the grid flags stale rows. Set staleAfterMs above the polling and heartbeat intervals. This measures delivery of poll signals, not upstream source completeness.

## 6.10 · Single-browser integration baseline

Use a free local port 5000 and 5173. Stop existing development servers first.
From the repository root in Git Bash, with .NET 10, Node and uv available, run

```bash
dotnet build backend/AlgoMonitor
npm --prefix frontend ci
uv run --with playwright python -m playwright install chromium
uv run --with playwright python checks/live_orders.py
```

The check starts its own servers and writes synthetic events to temporary SQLite.
It waits for each count before sending the next batch. It checks every REST key
and final state and samples two grid rows with the same target ID on different servers.

A development run with 500 ms polling and one headless Chromium client processed
20 batches of 500 events into 5,000 orders. Commit to visible count took 492 ms
median, 513 ms nearest-rank p95 and 520 ms maximum. These timings include polling
and browser observation. Sustained throughput, concurrent users and production
source latency remain unmeasured.
