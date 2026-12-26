# Order simulator

There are two simulators. `python run_monitor.py` opens the **studio** page. The **original** command line and page are still used by the browser tests. Both use port 8088, so run one at a time.

## Studio

Code: `studio/`. It writes to `data/studio.db`.

- **Generate:** Use Generate with simulator/studio/target_state.csv or upload a field,type CSV. Required fields are date/d, time/t, id_server/i, id_target/i and state/s. Optional make/i and leave/i. Extra lowercase identifiers support d,t,i,j,s,f,b. Types are synthetic examples, not general q schema conversion. Keep each column type stable between runs.
- **Replay:** Replay uses existing YAML file cases, or upload UTF-8 CSV with the five required column names, ISO dates and times or milliseconds since midnight. Each file represents one intraday stream. Fixed interval respects batch size. Original speed uses single events and nonnegative time differences. Fresh IDs are allocated per repeat. Preview shows source IDs before remapping. Run settings are temporary. XLSX worksheet selection requires openpyxl in simulator/.venv, e.g. from simulator run `uv pip install openpyxl`. Use trusted workbooks with date in the first column and cached values. The upload limit is 10 MB. Generation and parsing currently materialise the input in memory.

The generated `make` and `leave` quantities are synthetic.

## Original simulator

Code: `src/simulator/`. It writes to `data/simulator.db`.

Run from this directory in Git Bash with uv and Python 3.11+.

```bash
uv sync
uv run pytest -q
uv run ruff check .
uv run simulator normal
uv run simulator-ui
```

Open http://127.0.0.1:8088. Choose a case, then optionally override CSV, repeat,
interval, batch size or ID generation. Start runs a worker with its own SQLite
connection. Stop interrupts the wait between commits. Committed rows remain.
One panel process shares one worker across tabs. Run only one writer at a time,
including the CLI. The monitoring app can read the database while you replay.

### Configuration

Edit scenarios/simulator.yaml to persist defaults. Restart the panel after edits.
Put fictional CSVs under scenarios/orders. The database resolves relative to
the YAML and remains in the repository's data directory. Use an editable uv install.

- normal adds 40 events for 20 orders. load-test adds 4,000 events for 2,000 orders.
- after-filled sends a correction. performance adds 10,000 events for 5,000 orders.
- Blank batch size commits one row at positive intervals or one CSV replay at zero.
  Explicit batch sizes can span replays. Interval is the wait between batches.
- New IDs start above 1000 and the highest stored target ID. Disable remapping
  to replay existing keys. The panel counts distinct keys in the current run.
- Events/s measures average committed events since replay started. It does not
  measure delivery to the browser. The panel overrides never rewrite YAML.

Reset database asks for confirmation and deletes every target_state row in the
configured simulator database. It retains the schema. Restart or reconcile
the monitoring backend afterwards because the SQLite sequence can restart.

### Browser checks

From the repository root, stop local servers using ports 5000 and 5173 and run

```bash
dotnet build backend/AlgoMonitor
npm --prefix frontend ci
cd simulator
uv run playwright install chromium
uv run pytest -m integration -qs
```

The tests use temporary SQLite files. One drives the panel. The other starts
the development backend and frontend and calls the same execute function as
the CLI. It checks the expected results in scenarios/baseline.yaml, compares
all REST keys and states, and samples two grid rows. Each progress callback
waits for the visible count before the next batch. This measures latency
under a paced workload. It does not measure maximum sustained throughput.
