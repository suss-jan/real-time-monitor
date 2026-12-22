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

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
UI = "http://127.0.0.1:5173"


@contextmanager
def server(command, folder, url, **settings):
    # Start only the processes owned by this check
    process = subprocess.Popen(command, cwd=ROOT / folder,
                               env={**os.environ, **settings}, stdout=subprocess.DEVNULL)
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


def exercise(page, db):
    # Verify initial synchronisation
    page.goto(UI)
    status = page.get_by_role("status")
    status.filter(has_text="Live · 0 orders").wait_for()
    page.get_by_text("Poll signal · Fresh").wait_for()

    # Collect browser observation times for twenty separate commits
    samples = []
    expected = {}
    for batch in range(20):
        events = []
        for i in range(250):
            key = (1 + i % 2, 1001 + batch * 125 + i // 2)
            state = "Filled" if i % 2 == 0 else "Working"
            events.extend([(34200000, *key, "New"), (34201000, *key, state)])
            expected[key] = state

        # Commit 500 events and wait for the displayed count
        db.executemany("INSERT INTO target_state VALUES(NULL,'2026-12-16',?,?,?,?)", events)
        db.commit()
        start = time.perf_counter()
        page.wait_for_function(
            """n => document.querySelector('[role=status]').textContent.includes('Live · ' + n + ' orders')""",
            arg=len(expected))
        samples.append(1000 * (time.perf_counter() - start))

    # Compare every backend key and final state
    snapshot = page.request.get(UI + "/api/orders/snapshot").json()
    rows = snapshot["orders"]
    assert len(rows) == len(expected)
    assert {(r["serverId"], r["targetId"]): r["state"] for r in rows} == expected

    # Verify both server IDs for the same target in the grid
    page.get_by_role("searchbox").fill("3500")
    for state in ("Filled", "Working"):
        page.locator(f".ag-center-cols-container [data-state={state}]").first.wait_for()

    print(f"PASS {len(rows)} orders, {len(samples)} batches")
    print(f"Commit to visible count (ms) median={statistics.median(samples):.0f} "
          f"p95={sorted(samples)[18]:.0f} max={max(samples):.0f}")


def main():
    # Isolate the fixture from the simulator
    with tempfile.TemporaryDirectory() as folder, sync_playwright() as pw:
        path = Path(folder) / "fixture.db"
        with closing(sqlite3.connect(path)) as db:
            db.execute("CREATE TABLE target_state(seq INTEGER PRIMARY KEY, date TEXT, "
                       "time INTEGER, id_server INTEGER, id_target INTEGER, state TEXT)")

            # Launch the local backend and Vite proxy
            with server(["dotnet", "bin/Debug/net10.0/AlgoMonitor.dll"], "backend/AlgoMonitor",
                        "http://127.0.0.1:5000/api/orders/snapshot", DOTNET_ENVIRONMENT="Development",
                        OrderSource__Path=str(path), ASPNETCORE_URLS="http://127.0.0.1:5000"), \
                 server(["node", "node_modules/vite/bin/vite.js", "--host", "127.0.0.1",
                         "--strictPort"], "frontend", UI):
                browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
                try:
                    exercise(browser.new_page(), db)
                finally:
                    browser.close()


if __name__ == "__main__":
    main()
