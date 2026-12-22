"""Run from the repository root with Python 3.11+. Ctrl+C stops this launch only."""

import argparse
import os
import shutil
import socket
import sqlite3
import subprocess
import sys
import time
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SIM = ROOT / "simulator"
WEB = ROOT / "frontend"
API = ROOT / "backend" / "AlgoMonitor"
KDB = ROOT / "backend" / "KdbPreview"
DB = ROOT / "data" / "studio.db"
ENV = SIM / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
DOTNET = "dotnet"


def check(command, folder=ROOT):
    print(">", *map(str, command), flush=True)
    subprocess.run(command, cwd=folder, check=True)


def dependencies(local):
    if local and not ENV.exists():
        check(["uv", "sync"], SIM)
    if local:
        check([ENV, "-c", "import nicegui,yaml"], SIM)
    if not (WEB / "node_modules/vite/bin/vite.js").exists():
        check([shutil.which("npm") or "npm", "ci"], WEB)


def tests():
    dependencies(True)
    check([ENV, "-m", "pytest", "tests", "studio"], SIM)
    check([DOTNET, "test", "backend/AlgoMonitor.slnx"])
    for task in ["test", "build"]:
        check([shutil.which("npm") or "npm", "run", task], WEB)


def listening(port):
    with socket.socket() as sock:
        sock.settimeout(0.3)
        return sock.connect_ex(("127.0.0.1", port)) == 0


def shutdown(child):
    if child.poll() is not None:
        return
    child.terminate()
    try:
        child.wait(timeout=5)
    except subprocess.TimeoutExpired:
        child.kill()
        child.wait()


def launch(kdb):
    # Preflight the ports before changing any local state or starting child processes.
    ports = [5000, 5173] if kdb else [5000, 5173, 8088]
    for port in ports:
        if listening(port):
            raise SystemExit(
                f"Port {port} is occupied. Stop the existing service before launching."
            )
    dependencies(not kdb)
    project = KDB if kdb else API
    check([DOTNET, "build"], project)
    dll = project / "bin/Debug/net10.0" / f"{project.name}.dll"
    env = os.environ | {
        "DOTNET_ENVIRONMENT": "Development",
        "ASPNETCORE_URLS": "http://127.0.0.1:5000",
    }
    commands = []
    if not kdb:
        # Use a dedicated sandbox database. Never reset the developer's existing data.
        DB.parent.mkdir(exist_ok=True)
        with closing(sqlite3.connect(DB)) as db:
            db.execute("""CREATE TABLE IF NOT EXISTS target_state(
                seq INTEGER PRIMARY KEY,date TEXT NOT NULL,time INTEGER NOT NULL,
                id_server INTEGER NOT NULL,id_target INTEGER NOT NULL,state TEXT)""")
        env.update(
            OrderSource__Path=str(DB), OrderSource__Provider="Sqlite", STUDIO_DB=str(DB)
        )
        commands.append((8088, SIM, [ENV, "studio/panel.py"]))
    commands.extend(
        [
            (5000, project, [DOTNET, dll]),
            (
                5173,
                WEB,
                [
                    "node",
                    "node_modules/vite/bin/vite.js",
                    "--host",
                    "127.0.0.1",
                    "--strictPort",
                ],
            ),
        ]
    )
    children = []
    try:
        for port, folder, command in commands:
            child = subprocess.Popen(command, cwd=folder, env=env)
            children.append(child)
            for _ in range(300):
                if child.poll() is not None:
                    raise SystemExit(
                        f"Startup failed on port {port}. See output above."
                    )
                if listening(port):
                    break
                time.sleep(0.1)
            else:
                raise SystemExit(f"Timed out starting port {port}")
        if not kdb:
            print("Simulator  http://127.0.0.1:8088")
        page = "desk.html" if (WEB / "desk.html").exists() else ""
        print(
            "Orders     http://127.0.0.1:5173/" + page + "   ·   Ctrl+C to stop",
            flush=True,
        )
        while all(child.poll() is None for child in children):
            time.sleep(0.5)
        raise SystemExit("One service exited. Stopping this run.")
    finally:
        for child in reversed(children):
            shutdown(child)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "mode", nargs="?", choices=["run", "test", "probe", "kdb"], default="run"
    )
    mode = parser.parse_args().mode
    if mode == "test":
        tests()
    elif mode == "probe":
        check([DOTNET, "run", "--no-launch-profile", "--", "--probe"], KDB)
    else:
        launch(mode == "kdb")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("Stopped.")
    except (OSError, subprocess.CalledProcessError) as error:
        sys.exit(str(error))
