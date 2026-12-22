# Simulator and order desk review

Based on feature/6-live-updates at 62e2129. The existing .NET host, store, ingestion contracts, Python CLI, YAML and original blotter component remain intact. App.tsx selects the new Desk. The optional KdbPreview project is outside the normal solution.

## Local run

From the repository root in Git Bash with Python 3.11+, uv, .NET 10 SDK and Node 22.12+ or 24 installed, run `python run_monitor.py`. The launcher checks ports, uses the simulator virtual environment and frontend packages if present, runs uv sync or npm ci if absent and builds the .NET project. First use may need approved package feeds. If NiceGUI is missing in an existing environment, run `uv sync --project simulator` after reviewing local dependency changes. Stop other services on ports 5000, 8088 and 5173 first. Ctrl+C stops the children it started.

1. Open http://127.0.0.1:8088 and select Trading session. Preview then run. The fixture produces 360 events for 120 orders. On an empty database expect 60 Filled and 60 Working. HKT date, seeded quantities, three waves. The meaning of make and leave here is synthetic.
2. Open http://127.0.0.1:5173 and watch Live orders. If the standalone installer preserved a custom App.tsx, follow its /desk.html link. The live grid shows the five real fields. Advanced leaves missing values blank. Sample layout disconnects live updates and shows fictional enriched orders. Returning reconnects and loads a fresh snapshot.
3. The launcher appends to data/studio.db. For a clean run, stop services and move that database and any sidecars together to a backup folder before starting. The original data/simulator.db is untouched. Do not run the original simulator concurrently against the same database.
4. Use Generate with simulator/studio/target_state.csv or upload a field,type CSV. Required fields are date/d, time/t, id_server/i, id_target/i and state/s. Optional make/i and leave/i. Extra lowercase identifiers support d,t,i,j,s,f,b. Types are synthetic examples, not general q schema conversion. Keep each column type stable between runs.
5. Replay uses existing YAML file cases, or upload UTF-8 CSV with the five required column names, ISO dates and times or milliseconds since midnight. Each file represents one intraday stream. Fixed interval respects batch size. Original speed uses single events and nonnegative time differences. Fresh IDs are allocated per repeat. Preview shows source IDs before remapping. Run settings are temporary. XLSX worksheet selection requires openpyxl in simulator/.venv, e.g. from simulator run `uv pip install openpyxl`. Use trusted workbooks with date in the first column and cached values. The upload limit is 10 MB. Generation and parsing currently materialise the input in memory.
6. Run `python run_monitor.py test` for Python, xUnit, Vitest and frontend build. For browser integration stop all servers and run `uv run --no-sync python -m pytest -m integration -s` from simulator with local Chromium configured. These existing integration tests cover the original panel and live grid. The new panel has also been exercised separately in Chromium.

## Optional .NET KDB experiment

For an approved non-production loopback q IPC listener only. KdbSharp 0.3.0 is a third-party experimental dependency without TLS in this setup. Review it before restoring packages. The preview accepts no remote host, never starts the simulator, and issues only a fixed read query. The web routes are unauthenticated development routes. Use synthetic or approved test data only. No credentials in source, Git or command arguments.

- Set KDB_LOCAL_PORT to the local q port. If necessary supply KDB_USER and KDB_PASSWORD through your approved process environment. Do not put them in Vite variables. Never expose a remote q service to enable this demo.
- Run `python run_monitor.py probe` for a single read. After building you can run `python backend/KdbPreview/check_ipc.py` for a standalone fake IPC round trip. The fixture does not evaluate q.
- Run `python run_monitor.py kdb` only after the probe succeeds. It uses the same IOrderSource, coordinator, store, poller, publisher and browser contract through an independent preview host. Poll interval is two seconds. No automatic fallback.
- Requires an unkeyed append-only target_state with q date, time, two int IDs and symbol state. Requires raw read-query permission and .j.j. An endpoint that only accepts a named q function requires a different query. The offset is a row count within one stable session. More than 10,000 events per read fails closed. Stop and restart after any source reset, deletion, reordering or trading-day boundary. No reset detection, durable cursor or connection reuse. Do not use on a production feed. Verify q syntax, date and time types, authentication and local access with the database owner. No live KDB verification yet.

## Backend review for the next session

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
