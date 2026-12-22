# Order simulator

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

## Configuration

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

## Browser checks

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

## Optional side-by-side bootstrap for existing local projects

From simulator/ run `uv run --no-sync python bootstrap_simulator.py --apply` to add
a standalone reference panel under panel_610/. The script leaves existing files
alone. Use --ui to start it, --test for unit tests, --browser to verify installed
Chromium and --integration for browser tests. Set CHROMIUM_EXE to an absolute
path to override discovery. Install dependencies with uv sync if needed.
The panel uses your scenario YAML for CSV replays. Reset-on-start is disabled
and a separate confirmation clears the configured table. Stop other writers first.
A fresh checkout can simply use uv run simulator-ui without the bootstrap.
