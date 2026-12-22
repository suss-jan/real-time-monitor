"""Exercise the development blotter against a disposable SQLite database."""

import os
import shutil
import sqlite3
import statistics
import subprocess
import tempfile
import time
from contextlib import closing, contextmanager
from pathlib import Path
from urllib.request import urlopen

import pytest
from playwright.sync_api import sync_playwright

from simulator.config import CONFIG, load_config
from simulator.main import execute
from simulator.sqlite_writer import initialize_database

ROOT = Path(__file__).resolve().parents[3]
UI = "http://127.0.0.1:5173"


@contextmanager
def server(command, folder, url, **settings):
    # Start only the processes owned by this check
    process = subprocess.Popen(
        command,
        cwd=ROOT / folder,
        env={**{k: v for k, v in os.environ.items() if k != "PYTEST_CURRENT_TEST"}, **settings},
        stdout=subprocess.DEVNULL,
    )
    try:
        for _ in range(100):
            if process.poll() is not None:
                raise RuntimeError(f"{folder} exited. Check dependencies and ports.")
            try:
                with urlopen(url, timeout=1):
                    break
            except OSError:
                time.sleep(0.1)
        else:
            raise TimeoutError(url)
        yield
    finally:
        process.terminate()
        process.wait()


def exercise(page, path):
    # Verify initial synchronisation
    page.goto(UI)
    status = page.get_by_role("status")
    status.filter(has_text="Live · 0 orders").wait_for()
    page.get_by_text("Poll signal · Fresh").wait_for()

    # Wait for each committed batch to reach the dashboard
    baseline = load_config(CONFIG.with_name("baseline.yaml"))
    expected = baseline["expected"]
    samples = []

    def observe(report):
        page.wait_for_function(
            """n => document.querySelector('[role=status]').textContent.includes('Live · ' + n + ' orders')""",
            arg=report.orders,
        )
        samples.append(1000 * (time.perf_counter() - report.committed_at))

    # Run the simulator with an isolated database
    count = execute(CONFIG, baseline["simulatorCase"], database_path=path, progress=observe)
    assert count == expected["events"]

    # Compare every backend key and final state
    snapshot = page.request.get(UI + "/api/orders/snapshot").json()
    rows = snapshot["orders"]
    assert len(rows) == expected["orders"]
    assert sum(r["state"] == "Filled" for r in rows) == expected["filled"]
    assert sum(r["state"] == "Working" for r in rows) == expected["working"]
    actual = {(r["serverId"], r["targetId"]): r["state"] for r in rows}
    assert actual == {
        (1, 1001 + i): "Filled" if i % 2 == 0 else "Working" for i in range(expected["orders"])
    }

    # Check two final states in the grid
    for key, state in [(1001, "Filled"), (6000, "Working")]:
        page.get_by_role("searchbox").fill(str(key))
        page.locator(
            f'.ag-center-cols-container [row-id="1:{key}"] [data-state={state}]'
        ).wait_for()

    print(f"PASS {len(rows)} orders, {len(samples)} batches")
    print(
        f"Commit to visible count (ms) median={statistics.median(samples):.0f} "
        f"p95={sorted(samples)[(95 * len(samples) - 1) // 100]:.0f} max={max(samples):.0f}"
    )


@pytest.mark.integration
def test_live_orders():
    # Isolate the fixture from the simulator
    with tempfile.TemporaryDirectory() as folder, sync_playwright() as pw:
        path = Path(folder) / "fixture.db"
        with closing(sqlite3.connect(path)) as db:
            initialize_database(db)

            # Launch the local backend and Vite proxy
            with (
                server(
                    ["dotnet", "bin/Debug/net10.0/AlgoMonitor.dll"],
                    "backend/AlgoMonitor",
                    "http://127.0.0.1:5000/api/orders/snapshot",
                    DOTNET_ENVIRONMENT="Development",
                    OrderSource__Path=str(path),
                    ASPNETCORE_URLS="http://127.0.0.1:5000",
                ),
                server(
                    [
                        "node",
                        "node_modules/vite/bin/vite.js",
                        "--host",
                        "127.0.0.1",
                        "--strictPort",
                    ],
                    "frontend",
                    UI,
                ),
            ):
                browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
                try:
                    exercise(browser.new_page(), path)
                finally:
                    browser.close()
