"""Git Bash from simulator/: uv run --no-sync python bootstrap_simulator.py --apply"""

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REVISION = "1315756"


def find_browser():
    # Honour an explicit executable
    override = os.environ.get("CHROMIUM_EXE")
    if override:
        path = Path(override.strip('"')).expanduser()
        if not path.is_file():
            raise SystemExit(f"CHROMIUM_EXE does not exist: {path}")
        return path.resolve()

    # Search standard Windows browser caches
    home = Path.home()
    local = Path(os.environ.get("LOCALAPPDATA", home / "AppData/Local"))
    caches = [
        local / "ms-playwright",
        home / ".cache/ms-playwright",
        home / ".cache/puppeteer",
        local / "pyppeteer/local-chromium",
        local / "pyppeteer/pyppeteer/local-chromium",
        home / "Downloads",
        local / "Chromium",
        home / "Desktop",
        Path.cwd(),
    ]
    if os.environ.get("PLAYWRIGHT_BROWSERS_PATH") not in (None, "0"):
        caches.insert(0, Path(os.environ["PLAYWRIGHT_BROWSERS_PATH"]))

    # Prefer revision 1315756, including chrome-win and chrome-win64 layouts
    for cache in caches:
        if cache.is_dir():
            for folder in [*cache.glob("*" + REVISION + "*"), *cache.glob("*/*" + REVISION + "*")]:
                if folder.is_dir():
                    for path in folder.rglob("chrome.exe"):
                        return path.resolve()

    for name in ["chromium", "chromium-browser", "chrome", "msedge"]:
        found = shutil.which(name)
        if found:
            return Path(found)
    for base in [
        local,
        Path(os.environ.get("PROGRAMFILES", r"C:\Program Files")),
        Path(os.environ.get("PROGRAMFILES(X86)", r"C:\Program Files (x86)")),
    ]:
        for filename in [
            "Chromium/Application/chrome.exe",
            "Google/Chrome/Application/chrome.exe",
            "Microsoft/Edge/Application/msedge.exe",
        ]:
            if (base / filename).is_file():
                return base / filename
    return None


def browser_check():
    # Verify launch and JavaScript execution without downloading a browser
    from playwright.sync_api import sync_playwright

    path = find_browser()
    with sync_playwright() as pw:
        if not path:
            path = Path(pw.chromium.executable_path)
        if not path.is_file():
            raise SystemExit("Set CHROMIUM_EXE to the full path of your local chrome.exe")
        print("Testing", path, flush=True)
        browser = pw.chromium.launch(executable_path=str(path), headless=True)
        try:
            page = browser.new_page()
            page.set_content("<h1>Ready</h1>")
            if page.locator("h1").inner_text() != "Ready":
                raise SystemExit("Browser check failed")
            print("Browser check passed", browser.version)
        finally:
            browser.close()
    return str(path)


def main():
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    for option in ["apply", "browser", "ui", "test", "integration"]:
        mode.add_argument("--" + option, action="store_true")
    args = parser.parse_args()

    # Work only inside an existing simulator project
    root = Path.cwd()
    if (root / "simulator/pyproject.toml").exists():
        root = root / "simulator"
    if not (root / "scenarios/simulator.yaml").is_file() or not (root / "pyproject.toml").is_file():
        raise SystemExit("Run from simulator/ after moving scenarios into it.")
    os.chdir(root)
    out = root / "panel_610"
    if out.is_symlink():
        raise SystemExit("Refusing linked output directory")

    # Launch optional commands
    if args.browser:
        browser_check()
        return
    if args.integration or args.ui or args.test:
        if not out.is_dir():
            raise SystemExit("Run --apply first")
        if args.ui:
            subprocess.run([sys.executable, "-m", "panel_610.ui"], check=True)
        else:
            target = "panel_610/checks" if args.integration else "panel_610/checks/test_runner.py"
            if args.integration:
                os.environ["CHROMIUM_EXE"] = browser_check()
            subprocess.run(
                [sys.executable, "-m", "pytest", "-o", "addopts=", "-qs", target], check=True
            )
        return

    # Preview changes and reject local edits in the generated folder
    print("Target", out)
    missing = []
    for name, text in FILES.items():
        path = out / name
        if not path.resolve().is_relative_to(out.resolve()) or path.is_symlink():
            raise SystemExit(f"Unsafe path {path}")
        if path.exists():
            if path.read_text(encoding="utf-8") != text:
                raise SystemExit(f"Local changes preserved. Review {path} before reinstalling.")
        else:
            print("Create", path.relative_to(root))
            missing.append(name)
    if not args.apply:
        print("Preview only. Use --apply to install.")
        return

    # Stage new files without replacing the existing CLI, tests, configuration or database
    if missing:
        with tempfile.TemporaryDirectory(dir=root) as temp:
            stage = Path(temp) / "panel_610"
            for name in missing:
                path = stage / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(FILES[name], encoding="utf-8")
            if not out.exists():
                stage.rename(out)
            else:
                for name in missing:
                    (out / name).parent.mkdir(parents=True, exist_ok=True)
                    with (out / name).open("xb") as f:
                        f.write((stage / name).read_bytes())
    print("Panel installed. Run with --ui. Use --test for unit tests.")


FILES = {
    "__init__.py": '"""Local order load simulator."""\n',
    "checks/__init__.py": "",
    "checks/test_live_orders.py": '"""Exercise the development blotter against a disposable SQLite '
    'database."""\n'
    "\n"
    "import os\n"
    "import sqlite3\n"
    "import statistics\n"
    "import subprocess\n"
    "import tempfile\n"
    "import time\n"
    "from contextlib import closing, contextmanager\n"
    "from pathlib import Path\n"
    "from urllib.request import urlopen\n"
    "\n"
    "from playwright.sync_api import sync_playwright\n"
    "\n"
    "from panel_610.config import load_config\n"
    "from panel_610.main import execute\n"
    "from panel_610.sqlite_writer import initialize_database\n"
    "\n"
    "ROOT = Path(__file__).resolve().parents[3]\n"
    'UI = "http://127.0.0.1:5173"\n'
    "\n"
    "\n"
    "@contextmanager\n"
    "def server(command, folder, url, **settings):\n"
    "    # Start only the processes owned by this check\n"
    "    process = subprocess.Popen(\n"
    "        command,\n"
    "        cwd=ROOT / folder,\n"
    "        env={**{k: v for k, v in os.environ.items() if k != "
    '"PYTEST_CURRENT_TEST"}, **settings},\n'
    "        stdout=subprocess.DEVNULL,\n"
    "    )\n"
    "    try:\n"
    "        for _ in range(100):\n"
    "            if process.poll() is not None:\n"
    '                raise RuntimeError(f"{folder} exited. Check dependencies '
    'and ports.")\n'
    "            try:\n"
    "                with urlopen(url, timeout=1):\n"
    "                    break\n"
    "            except OSError:\n"
    "                time.sleep(0.1)\n"
    "        else:\n"
    "            raise TimeoutError(url)\n"
    "        yield\n"
    "    finally:\n"
    "        process.terminate()\n"
    "        process.wait()\n"
    "\n"
    "\n"
    "def exercise(page, path):\n"
    "    # Verify initial synchronisation\n"
    "    page.goto(UI)\n"
    '    status = page.get_by_role("status")\n'
    '    status.filter(has_text="Live · 0 orders").wait_for()\n'
    '    page.get_by_text("Poll signal · Fresh").wait_for()\n'
    "\n"
    "    # Wait for each committed batch to reach the dashboard\n"
    '    baseline = load_config(CONFIG.with_name("baseline.yaml"))\n'
    '    expected = baseline["expected"]\n'
    "    samples = []\n"
    "\n"
    "    def observe(report):\n"
    "        page.wait_for_function(\n"
    '            """n => '
    "document.querySelector('[role=status]').textContent.includes('Live · ' + n "
    '+ \' orders\')""",\n'
    "            arg=report.orders,\n"
    "        )\n"
    "        samples.append(1000 * (time.perf_counter() - "
    "report.committed_at))\n"
    "\n"
    "    # Run the simulator with an isolated database\n"
    '    count = execute(CONFIG, baseline["simulatorCase"], database_path=path, '
    "progress=observe)\n"
    '    assert count == expected["events"]\n'
    "\n"
    "    # Compare every backend key and final state\n"
    '    snapshot = page.request.get(UI + "/api/orders/snapshot").json()\n'
    '    rows = snapshot["orders"]\n'
    '    assert len(rows) == expected["orders"]\n'
    '    assert sum(r["state"] == "Filled" for r in rows) == '
    'expected["filled"]\n'
    '    assert sum(r["state"] == "Working" for r in rows) == '
    'expected["working"]\n'
    '    actual = {(r["serverId"], r["targetId"]): r["state"] for r in rows}\n'
    "    assert actual == {\n"
    '        (1, 1001 + i): "Filled" if i % 2 == 0 else "Working" for i in '
    'range(expected["orders"])\n'
    "    }\n"
    "\n"
    "    # Check two final states in the grid\n"
    '    for key, state in [(1001, "Filled"), (6000, "Working")]:\n'
    '        page.get_by_role("searchbox").fill(str(key))\n'
    "        page.locator(\n"
    '            f\'.ag-center-cols-container [row-id="1:{key}"] '
    "[data-state={state}]'\n"
    "        ).wait_for()\n"
    "\n"
    '    print(f"PASS {len(rows)} orders, {len(samples)} batches")\n'
    "    print(\n"
    '        f"Commit to visible count (ms) '
    'median={statistics.median(samples):.0f} "\n'
    '        f"p95={sorted(samples)[(95 * len(samples) - 1) // 100]:.0f} '
    'max={max(samples):.0f}"\n'
    "    )\n"
    "\n"
    "\n"
    "def test_live_orders():\n"
    "    # Isolate the fixture from the simulator\n"
    "    with tempfile.TemporaryDirectory() as folder, sync_playwright() as "
    "pw:\n"
    '        path = Path(folder) / "fixture.db"\n'
    "        with closing(sqlite3.connect(path)) as db:\n"
    "            initialize_database(db)\n"
    "\n"
    "            # Launch the local backend and Vite proxy\n"
    "            with (\n"
    "                server(\n"
    '                    ["dotnet", "bin/Debug/net10.0/AlgoMonitor.dll"],\n'
    '                    "backend/AlgoMonitor",\n'
    '                    "http://127.0.0.1:5000/api/orders/snapshot",\n'
    '                    DOTNET_ENVIRONMENT="Development",\n'
    "                    OrderSource__Path=str(path),\n"
    '                    ASPNETCORE_URLS="http://127.0.0.1:5000",\n'
    "                ),\n"
    "                server(\n"
    "                    [\n"
    '                        "node",\n'
    '                        "node_modules/vite/bin/vite.js",\n'
    '                        "--host",\n'
    '                        "127.0.0.1",\n'
    '                        "--strictPort",\n'
    "                    ],\n"
    '                    "frontend",\n'
    "                    UI,\n"
    "                ),\n"
    "            ):\n"
    "                browser = "
    'pw.chromium.launch(executable_path=os.environ["CHROMIUM_EXE"])\n'
    "                try:\n"
    "                    exercise(browser.new_page(), path)\n"
    "                finally:\n"
    "                    browser.close()\n"
    "\n"
    'CONFIG = Path(__file__).resolve().parents[1] / "fixtures/simulator.yaml"\n',
    "checks/test_panel.py": "from pathlib import Path\n"
    "import os\n"
    "import shutil\n"
    "import socket\n"
    "import sys\n"
    "\n"
    "from playwright.sync_api import expect, sync_playwright\n"
    "\n"
    "\n"
    "from .test_live_orders import server\n"
    "\n"
    "\n"
    "def test_panel(tmp_path):\n"
    "    # Run a separate panel with an isolated scenario directory\n"
    '    directory = tmp_path / "simulator" / "scenarios"\n'
    "    shutil.copytree(CONFIG.parent, directory)\n"
    '    script = "import sys; from pathlib import Path; from panel_610.ui import '
    'main; main(Path(sys.argv[1]),int(sys.argv[2]))"\n'
    "    with socket.socket() as sock:\n"
    '        sock.bind(("127.0.0.1", 0))\n'
    "        port = sock.getsockname()[1]\n"
    '    url = f"http://127.0.0.1:{port}"\n'
    "    with (\n"
    "        server(\n"
    '            [sys.executable, "-c", script, str(directory / CONFIG.name), '
    "str(port)],\n"
    '            "simulator",\n'
    "            url,\n"
    "        ),\n"
    "        sync_playwright() as pw,\n"
    "    ):\n"
    "        browser = "
    'pw.chromium.launch(executable_path=os.environ["CHROMIUM_EXE"])\n'
    "        page = browser.new_page()\n"
    "        page.goto(url)\n"
    "\n"
    "        def click(name):\n"
    '            page.get_by_role("button", name=name, exact=True).click()\n'
    "\n"
    "        # Stop a running replay\n"
    '        click("Start")\n'
    '        expect(page.get_by_text("Running", exact=True)).to_be_visible()\n'
    '        click("Stop")\n'
    '        expect(page.get_by_text("Stopped", exact=True)).to_be_visible()\n'
    "\n"
    "        # Run with temporary overrides\n"
    '        page.get_by_label("Interval (ms)", exact=True).fill("0")\n'
    '        page.get_by_label("Repeat", exact=True).fill("3")\n'
    '        click("Start")\n'
    '        expect(page.get_by_text("Completed", exact=True)).to_be_visible()\n'
    '        expect(page.get_by_text("12 / 12 events", exact=True)).to_be_visible()\n'
    "\n"
    "        # Confirm the isolated reset\n"
    '        click("Reset database")\n'
    '        click("Clear orders")\n'
    '        expect(page.get_by_text("Cleared", exact=True)).to_be_visible()\n'
    "        browser.close()\n"
    "\n"
    'CONFIG = Path(__file__).resolve().parents[1] / "fixtures/simulator.yaml"\n',
    "checks/test_runner.py": "from pathlib import Path\n"
    "import sqlite3\n"
    "from contextlib import closing\n"
    "from threading import Event\n"
    "\n"
    "import pytest\n"
    "\n"
    "from panel_610.main import execute\n"
    "from panel_610.sqlite_writer import reset\n"
    "\n"
    "\n"
    "def test_progress_and_ids(tmp_path):\n"
    '    path = tmp_path / "test.db"\n'
    "    reports = []\n"
    "    assert (\n"
    "        execute(\n"
    "            CONFIG,\n"
    '            "normal",\n'
    "            database_path=path,\n"
    '            overrides={"batchSize": 3, "repeat": 2, "intervalMs": 0},\n'
    "            progress=reports.append,\n"
    "        )\n"
    "        == 8\n"
    "    )\n"
    "    assert [p.events for p in reports] == [3, 6, 8]\n"
    "    assert reports[-1].orders == 4\n"
    "    assert reports[-1].total == 8\n"
    '    execute(CONFIG, "after-filled", database_path=path, '
    'overrides={"intervalMs": 0})\n'
    "    with closing(sqlite3.connect(path)) as db:\n"
    "        assert db.execute(\n"
    '            "select distinct id_target from target_state order by id_target"\n'
    "        ).fetchall() == [(i,) for i in range(1001, 1006)]\n"
    "        assert db.execute(\n"
    '            "select state from target_state order by seq desc limit 1"\n'
    '        ).fetchone() == ("Working",)\n'
    "    reset(path)\n"
    "    with closing(sqlite3.connect(path)) as db:\n"
    '        assert db.execute("select count(*) from target_state").fetchone() == '
    "(0,)\n"
    "\n"
    "\n"
    "def test_stop_after_first_commit(tmp_path):\n"
    "    stop = Event()\n"
    '    path = tmp_path / "test.db"\n'
    "    count = execute(CONFIG, database_path=path, stop=stop, progress=lambda _: "
    "stop.set())\n"
    "    assert count == 1\n"
    "    with closing(sqlite3.connect(path)) as db:\n"
    '        assert db.execute("select count(*) from target_state").fetchone() == '
    "(1,)\n"
    "\n"
    "\n"
    "def test_reuse_ids(tmp_path):\n"
    "    reports = []\n"
    "    execute(\n"
    "        CONFIG,\n"
    '        database_path=tmp_path / "test.db",\n'
    '        overrides={"generateNewIds": False, "intervalMs": 0},\n'
    "        progress=reports.append,\n"
    "    )\n"
    "    assert (reports[-1].events, reports[-1].orders) == (40, 2)\n"
    "\n"
    "\n"
    "@pytest.mark.parametrize(\n"
    '    "bad",\n'
    "    [\n"
    '        {"repeat": 0},\n'
    '        {"batchSize": 0},\n'
    '        {"intervalMs": -1},\n'
    '        {"generateNewIds": 1},\n'
    '        {"file": "../outside.csv"},\n'
    "    ],\n"
    ")\n"
    "def test_invalid_settings_do_not_create_database(tmp_path, bad):\n"
    '    path = tmp_path / "test.db"\n'
    "    with pytest.raises(ValueError):\n"
    "        execute(CONFIG, database_path=path, overrides=bad)\n"
    "    assert not path.exists()\n"
    "\n"
    "\n"
    "def test_same_target_on_two_servers(tmp_path):\n"
    "    # Replay identical target IDs on different servers\n"
    '    (tmp_path / "orders").mkdir()\n'
    '    (tmp_path / "orders/normal.csv").write_text(\n'
    '        "date,time,id_server,id_target,state\\n"\n'
    '        "2026-12-16,09:30:00,1,1001,Working\\n"\n'
    '        "2026-12-16,09:30:00,2,1001,Filled\\n"\n'
    "    )\n"
    '    config = tmp_path / "simulator.yaml"\n'
    "    config.write_bytes(CONFIG.read_bytes())\n"
    '    path = tmp_path / "test.db"\n'
    "    reports = []\n"
    "    execute(\n"
    "        config,\n"
    "        database_path=path,\n"
    '        overrides={"generateNewIds": False, "repeat": 1, "intervalMs": 0},\n'
    "        progress=reports.append,\n"
    "    )\n"
    "    assert reports[-1].orders == 2\n"
    "\n"
    "\n"
    "def test_cli_load_test(tmp_path, monkeypatch, capsys):\n"
    "    # Run the CLI against a disposable database\n"
    "    from shutil import copytree\n"
    "\n"
    "    from panel_610 import main\n"
    "\n"
    '    directory = tmp_path / "simulator" / "scenarios"\n'
    "    copytree(CONFIG.parent, directory)\n"
    '    monkeypatch.setattr(main, "CONFIG", directory / CONFIG.name)\n'
    '    monkeypatch.setattr("sys.argv", ["simulator", "load-test"])\n'
    "    main.main()\n"
    '    assert "4000 events" in capsys.readouterr().out\n'
    "\n"
    'CONFIG = Path(__file__).resolve().parents[1] / "fixtures/simulator.yaml"\n',
    "config.py": "from pathlib import Path\n"
    "\n"
    "import yaml\n"
    "\n"
    'CONFIG = Path(__file__).resolve().parents[1] / "scenarios" / "simulator.yaml"\n'
    "\n"
    "\n"
    "def load_config(path):\n"
    '    return yaml.safe_load(path.read_text(encoding="utf-8"))\n'
    "\n"
    "\n"
    "def resolve_scenario(config, case_name=None, overrides=None):\n"
    "    # Merge temporary overrides without modifying YAML\n"
    '    case = case_name or config["defaultCase"]\n'
    '    if case not in config["cases"]:\n'
    '        raise ValueError(f"Unknown scenario {case}")\n'
    '    settings = config["defaults"] | config["cases"][case] | (overrides or {})\n'
    '    settings.setdefault("batchSize", 1 if settings["intervalMs"] else None)\n'
    "    validate_scenario(settings)\n"
    "    return settings\n"
    "\n"
    "\n"
    "def validate_scenario(settings):\n"
    "    # Validate counts and timings before starting a writer\n"
    '    for field, minimum in (("repeat", 1), ("intervalMs", 0), ("batchSize", 1)):\n'
    "        value = settings.get(field)\n"
    '        if field == "batchSize" and value is None:\n'
    "            continue\n"
    "        if type(value) is not int or value < minimum:\n"
    '            raise ValueError(f"{field} must be an integer >= {minimum}")\n'
    '    if type(settings["generateNewIds"]) is not bool:\n'
    '        raise ValueError("generateNewIds must be boolean")\n'
    '    if not isinstance(settings.get("file"), str) or not settings["file"].strip():\n'
    '        raise ValueError("Select a CSV file")\n'
    "\n"
    "\n"
    "def database(config_path):\n"
    '    return (config_path.parent / load_config(config_path)["database"]).resolve()\n',
    "fixtures/baseline.yaml": "simulatorCase: performance\n"
    "expected:\n"
    "  events: 10000\n"
    "  orders: 5000\n"
    "  filled: 2500\n"
    "  working: 2500\n",
    "fixtures/orders/after-filled.csv": "date,time,id_server,id_target,state\n"
    "2026-12-16,09:30:00.000,1,1001,Filled\n"
    "2026-12-16,09:30:01.000,1,1001,Working\n",
    "fixtures/orders/normal.csv": "date,time,id_server,id_target,state\n"
    "2026-12-16,09:30:00.000,1,1001,New\n"
    "2026-12-16,09:30:01.000,1,1001,Working\n"
    "2026-12-16,09:30:02.000,1,1002,Working\n"
    "2026-12-16,09:30:03.000,1,1001,Filled\n",
    "fixtures/simulator.yaml": "database: ../../data/simulator.db\n"
    "defaultCase: normal\n"
    "defaults:\n"
    "  intervalMs: 100\n"
    "  repeat: 1\n"
    "  generateNewIds: true\n"
    "cases:\n"
    "  normal:\n"
    "    file: orders/normal.csv\n"
    "    intervalMs: 500\n"
    "    repeat: 10\n"
    "  after-filled:\n"
    "    file: orders/after-filled.csv\n"
    "  load-test:\n"
    "    file: orders/normal.csv\n"
    "    intervalMs: 0\n"
    "    repeat: 1000\n"
    "  performance:\n"
    "    file: orders/normal.csv\n"
    "    repeat: 2500\n"
    "    batchSize: 500\n"
    "    intervalMs: 0\n",
    "id_allocator.py": "from dataclasses import replace\n"
    "\n"
    "\n"
    "class TargetIdAllocator:\n"
    "    def __init__(self, first_id):\n"
    "        self._next_id = first_id\n"
    "\n"
    "    def remap(self, rows):\n"
    "        # Keep all events for one order together within this replay\n"
    "        mapping = {}\n"
    "        result = []\n"
    "        for row in rows:\n"
    "            key = (row.id_server, row.id_target)\n"
    "            if key not in mapping:\n"
    "                if self._next_id > 2147483647:\n"
    '                    raise OverflowError("Target ID range exhausted")\n'
    "                mapping[key] = self._next_id\n"
    "                self._next_id += 1\n"
    "            result.append(replace(row, id_target=mapping[key]))\n"
    "        return result\n",
    "main.py": "import argparse\n"
    "import sqlite3\n"
    "from contextlib import closing\n"
    "\n"
    "from .config import CONFIG, load_config, resolve_scenario\n"
    "from .scenario_runner import run_scenario\n"
    "from .sqlite_writer import initialize_database\n"
    "\n"
    "\n"
    "def execute(\n"
    "    config_path=CONFIG,\n"
    "    case_name=None,\n"
    "    *,\n"
    "    database_path=None,\n"
    "    overrides=None,\n"
    "    stop=None,\n"
    "    progress=None,\n"
    "):\n"
    "    # Resolve paths relative to the scenario file\n"
    "    config = load_config(config_path)\n"
    "    case = resolve_scenario(config, case_name, overrides)\n"
    '    csv_file = (config_path.parent / case["file"]).resolve()\n'
    "    if (\n"
    "        not csv_file.is_relative_to(config_path.parent.resolve())\n"
    '        or csv_file.suffix.lower() != ".csv"\n'
    "    ):\n"
    '        raise ValueError("CSV must be inside the scenario directory")\n'
    '    path = database_path or (config_path.parent / config["database"]).resolve()\n'
    "    path.parent.mkdir(parents=True, exist_ok=True)\n"
    "\n"
    "    # Keep the connection on the calling worker\n"
    "    with closing(sqlite3.connect(path)) as conn:\n"
    "        initialize_database(conn)\n"
    "        return run_scenario(\n"
    "            conn,\n"
    "            csv_file,\n"
    '            interval_ms=case["intervalMs"],\n'
    '            repeat=case["repeat"],\n'
    '            generate_new_ids=case["generateNewIds"],\n'
    '            batch_size=case["batchSize"],\n'
    "            stop=stop,\n"
    "            progress=progress,\n"
    "        )\n"
    "\n"
    "\n"
    "def main():\n"
    "    parser = argparse.ArgumentParser()\n"
    '    parser.add_argument("case", nargs="?")\n'
    '    print(f"Committed {execute(CONFIG, parser.parse_args().case)} events")\n',
    "metrics.py": "from dataclasses import dataclass\n"
    "\n"
    "\n"
    "@dataclass(frozen=True, slots=True)\n"
    "class Progress:\n"
    "    events: int\n"
    "    orders: int\n"
    "    total: int\n"
    "    elapsed: float\n"
    "    committed_at: float\n"
    "\n"
    "    @property\n"
    "    def rate(self):\n"
    "        return self.events / self.elapsed if self.elapsed else 0\n",
    "models.py": "from dataclasses import dataclass\n"
    "\n"
    "\n"
    "@dataclass(frozen=True, slots=True)\n"
    "class TargetStateRow:\n"
    "    date: str\n"
    "    time: int\n"
    "    id_server: int\n"
    "    id_target: int\n"
    "    state: str\n",
    "scenario_reader.py": "from csv import DictReader\n"
    "from datetime import date, time\n"
    "\n"
    "from .models import TargetStateRow\n"
    "\n"
    "\n"
    "def read_target_states(path):\n"
    "    rows = []\n"
    '    with path.open(encoding="utf-8-sig", newline="") as stream:\n'
    "        for row in DictReader(stream):\n"
    "            # Preserve the source clock as milliseconds since midnight\n"
    '            t = time.fromisoformat(row["time"])\n'
    "            ms = ((t.hour * 60 + t.minute) * 60 + t.second) * 1000 + t.microsecond "
    "// 1000\n"
    '            server, target = int(row["id_server"]), int(row["id_target"])\n'
    "            if not all(0 < key <= 2147483647 for key in (server, target)):\n"
    '                raise ValueError("Invalid order key")\n'
    "            rows.append(\n"
    "                TargetStateRow(\n"
    '                    date.fromisoformat(row["date"]).isoformat(),\n'
    "                    ms,\n"
    "                    server,\n"
    "                    target,\n"
    '                    row["state"] or "",\n'
    "                )\n"
    "            )\n"
    "    if not rows:\n"
    '        raise ValueError("Empty scenario")\n'
    "    return rows\n",
    "scenario_runner.py": "from itertools import islice\n"
    "from threading import Event\n"
    "from time import perf_counter\n"
    "\n"
    "from .id_allocator import TargetIdAllocator\n"
    "from .metrics import Progress\n"
    "from .scenario_reader import read_target_states\n"
    "from .sqlite_writer import append_rows, get_next_target_id\n"
    "\n"
    "\n"
    "def run_scenario(\n"
    "    conn,\n"
    "    csv_file,\n"
    "    *,\n"
    "    interval_ms,\n"
    "    repeat,\n"
    "    generate_new_ids,\n"
    "    batch_size=None,\n"
    "    stop=None,\n"
    "    progress=None,\n"
    "):\n"
    "    # Prepare a single replay stream\n"
    "    rows = read_target_states(csv_file)\n"
    "    allocator = TargetIdAllocator(get_next_target_id(conn)) if generate_new_ids "
    "else None\n"
    "    size = batch_size or (1 if interval_ms else len(rows))\n"
    "    stop = stop or Event()\n"
    "    total = len(rows) * repeat\n"
    "    stream = (row for _ in range(repeat) for row in (allocator.remap(rows) if "
    "allocator else rows))\n"
    "\n"
    "    # Commit batches until completion or cancellation\n"
    "    seen = set()\n"
    "    count = 0\n"
    "    start = perf_counter()\n"
    "    while count < total and not stop.is_set():\n"
    "        if count and interval_ms and stop.wait(interval_ms / 1000):\n"
    "            break\n"
    "        batch = list(islice(stream, min(size, total - count)))\n"
    "        if stop.is_set():\n"
    "            break\n"
    "        append_rows(conn, batch)\n"
    "        committed = perf_counter()\n"
    "        count += len(batch)\n"
    "\n"
    "        # Report only committed orders\n"
    "        if progress:\n"
    "            seen.update((row.id_server, row.id_target) for row in batch)\n"
    "            progress(Progress(count, len(seen), total, committed - start, "
    "committed))\n"
    "    return count\n",
    "sqlite_writer.py": "import sqlite3\n"
    "from contextlib import closing\n"
    "\n"
    "\n"
    "def initialize_database(conn):\n"
    '    conn.execute("""CREATE TABLE IF NOT EXISTS target_state(\n'
    "        seq INTEGER PRIMARY KEY, date TEXT NOT NULL, time INTEGER NOT NULL,\n"
    '        id_server INTEGER NOT NULL, id_target INTEGER NOT NULL, state TEXT)""")\n'
    "\n"
    "\n"
    "def get_next_target_id(conn):\n"
    "    return (\n"
    '        max(1000, conn.execute("SELECT coalesce(max(id_target),0) FROM '
    'target_state").fetchone()[0])\n'
    "        + 1\n"
    "    )\n"
    "\n"
    "\n"
    "def append_rows(conn, rows):\n"
    "    # Commit each batch before reporting progress\n"
    "    with conn:\n"
    "        conn.executemany(\n"
    '            "INSERT INTO target_state(date,time,id_server,id_target,state) '
    'VALUES(?,?,?,?,?)",\n'
    "            ((r.date, r.time, r.id_server, r.id_target, r.state) for r in rows),\n"
    "        )\n"
    "\n"
    "\n"
    "def reset(path):\n"
    "    # Clear only the configured simulator table\n"
    "    if path.exists():\n"
    "        with closing(sqlite3.connect(path)) as conn, conn:\n"
    '            conn.execute("DELETE FROM target_state")\n',
    "ui.py": "from threading import Event, Thread\n"
    "from time import perf_counter\n"
    "\n"
    "from nicegui import ui\n"
    "\n"
    "from .config import CONFIG, database, load_config, resolve_scenario\n"
    "from .main import execute\n"
    "from .metrics import Progress\n"
    "from .sqlite_writer import reset\n"
    "\n"
    "\n"
    "class Controller:\n"
    '    """One writer shared by all local browser tabs."""\n'
    "\n"
    "    def __init__(self, path):\n"
    "        self.path = path\n"
    "        self.stop = Event()\n"
    '        self.state = "Idle"\n'
    "        self.report = Progress(0, 0, 0, 0, 0)\n"
    "        self.worker = None\n"
    "\n"
    "    @property\n"
    "    def busy(self):\n"
    "        return bool(self.worker and self.worker.is_alive())\n"
    "\n"
    "    def start(self, case, settings):\n"
    "        if self.busy:\n"
    "            return\n"
    "\n"
    "        # Initialise run statistics\n"
    "        self.stop.clear()\n"
    "        self.report = Progress(0, 0, 0, 0, 0)\n"
    "        self.started = perf_counter()\n"
    '        self.state = "Running"\n'
    "\n"
    "        def progress(value):\n"
    "            self.report = value\n"
    "\n"
    "        def replay():\n"
    "            try:\n"
    "                execute(self.path, case, overrides=settings, stop=self.stop, "
    "progress=progress)\n"
    '                self.state = "Stopped" if self.stop.is_set() else "Completed"\n'
    "            except Exception as error:\n"
    '                self.state = f"Failed · {error}"\n'
    "\n"
    "        # Open SQLite on the worker thread\n"
    "        self.worker = Thread(target=replay, daemon=True)\n"
    "        self.worker.start()\n"
    "\n"
    "\n"
    "def main(path=CONFIG, port=8088):\n"
    "    controller = Controller(path)\n"
    "    config = load_config(path)\n"
    "    # Offer CSV replays only. Keep destructive actions behind explicit confirmation.\n"
    '    config["cases"] = {k:v for k,v in config["cases"].items() if v.get("file") and '
    'v.get("action","replay") == "replay"}\n'
    '    if config["defaultCase"] not in config["cases"]:\n'
    '        config["defaultCase"] = next(iter(config["cases"]))\n'
    "    reset_path = database(path)\n"
    "    files = sorted(\n"
    '        str(p.relative_to(path.parent)).replace(chr(92), "/")\n'
    '        for p in (path.parent / "orders").glob("*.csv")\n'
    "    )\n"
    "\n"
    '    @ui.page("/")\n'
    "    def panel():\n"
    '        ui.colors(primary="#116458")\n'
    '        ui.query("body").style("background:#f2f6f7;color:#173344")\n'
    '        with ui.column().classes("w-full max-w-3xl mx-auto p-6 gap-5"):\n'
    '            with ui.row().classes("w-full items-center justify-between"):\n'
    '                ui.label("Order simulator").classes("text-3xl font-bold")\n'
    '                state = ui.badge("Idle").classes("text-sm px-3 py-2")\n'
    "\n"
    "            # Configure the replay\n"
    '            with ui.card().classes("w-full p-6 gap-5"):\n'
    '                with ui.grid(columns=2).classes("w-full gap-5"):\n'
    "                    case = ui.select(\n"
    '                        list(config["cases"]), label="Scenario", value=config["defaultCase"]\n'
    "                    )\n"
    '                    file = ui.select(files, label="CSV file")\n'
    '                    repeat = ui.number("Repeat", min=1, step=1)\n'
    '                    interval = ui.number("Interval (ms)", min=0, step=1)\n'
    '                    size = ui.number("Batch size", min=1, max=100000, step=1)\n'
    '                    fresh = ui.switch("Generate new IDs")\n'
    "                ui.label(\n"
    '                    "Append only. Reset-on-start is disabled here. Use Reset database to clear '
    'rows."\n'
    '                ).classes("text-grey-8")\n'
    "\n"
    "                # Load the selected YAML defaults\n"
    "                def load():\n"
    "                    settings = resolve_scenario(config, case.value)\n"
    '                    file.value = settings["file"]\n'
    '                    repeat.value = settings["repeat"]\n'
    '                    interval.value = settings["intervalMs"]\n'
    '                    size.value = settings["batchSize"]\n'
    "                    size.props('placeholder=\"Auto\"')\n"
    '                    fresh.value = settings["generateNewIds"]\n'
    "\n"
    "                case.on_value_change(load)\n"
    "                load()\n"
    "\n"
    "                def start():\n"
    "                    values = [repeat.value, interval.value, size.value]\n"
    "                    if any(v is None or not float(v).is_integer() for v in values[:2]) or (\n"
    "                        size.value is not None and not float(size.value).is_integer()\n"
    "                    ):\n"
    '                        ui.notify("Enter whole numbers", type="warning")\n'
    "                        return\n"
    "                    controller.start(\n"
    "                        case.value,\n"
    "                        dict(\n"
    "                            resetOnStart=False,\n"
    "                            file=file.value,\n"
    "                            repeat=int(repeat.value),\n"
    "                            intervalMs=int(interval.value),\n"
    "                            batchSize=None if size.value is None else int(size.value),\n"
    "                            generateNewIds=fresh.value,\n"
    "                        ),\n"
    "                    )\n"
    "\n"
    "                # Confirm the selected database before clearing rows\n"
    "                with ui.dialog() as dialog, ui.card():\n"
    '                    ui.label("Clear all target_state rows?").classes("text-lg font-bold")\n'
    "                    ui.label(str(reset_path))\n"
    '                    ui.label("Restart or reconcile the backend afterwards to reload the '
    'store.")\n'
    "\n"
    "                    def clear():\n"
    "                        dialog.close()\n"
    "                        if controller.busy:\n"
    "                            return\n"
    "                        try:\n"
    "                            reset(reset_path)\n"
    '                            controller.state = "Cleared"\n'
    "                            controller.report = Progress(0, 0, 0, 0, 0)\n"
    "                        except Exception as error:\n"
    '                            ui.notify(str(error), type="negative")\n'
    "\n"
    "                    with ui.row():\n"
    '                        ui.button("Cancel", on_click=dialog.close).props("flat")\n'
    '                        ui.button("Clear orders", on_click=clear, color="negative")\n'
    "\n"
    '                with ui.row().classes("w-full items-center"):\n'
    '                    run = ui.button("Start", on_click=start)\n'
    '                    stop = ui.button("Stop", on_click=controller.stop.set).props("outline")\n'
    "                    ui.space()\n"
    "                    wipe = ui.button(\n"
    '                        "Reset database", on_click=dialog.open, color="negative"\n'
    '                    ).props("flat")\n'
    "\n"
    "            # Display committed events and average throughput\n"
    '            with ui.card().classes("w-full p-6"):\n'
    '                events = ui.label().classes("text-xl font-bold")\n'
    "                bar = ui.linear_progress(value=0, show_value=False)\n"
    '                with ui.row().classes("w-full justify-between"):\n'
    "                    orders = ui.label()\n"
    "                    rate = ui.label()\n"
    "                    elapsed = ui.label()\n"
    "\n"
    "            def render():\n"
    "                p = controller.report\n"
    "                busy = controller.busy\n"
    "                seconds = perf_counter() - controller.started if busy else p.elapsed\n"
    "                state.set_text(controller.state)\n"
    '                events.set_text(f"{p.events:,} / {p.total:,} events")\n'
    "                bar.value = p.events / p.total if p.total else 0\n"
    '                orders.set_text(f"{p.orders:,} unique orders")\n'
    '                rate.set_text(f"{p.events / seconds if seconds else 0:,.1f} events/s")\n'
    '                elapsed.set_text(f"{seconds:.1f} s elapsed")\n'
    "                stop.set_enabled(busy)\n"
    "                for control in (run, wipe, case, file, repeat, interval, size, fresh):\n"
    "                    control.set_enabled(not busy)\n"
    "\n"
    "            render()\n"
    "            ui.timer(0.25, render)\n"
    "\n"
    '    ui.run(host="127.0.0.1", port=port, title="Order simulator", show=False, reload=False)\n'
    "\n"
    'if __name__ == "__main__":\n'
    "    main()\n",
}

if __name__ == "__main__":
    main()
