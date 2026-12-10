"""Root entry point for the independent Algo Monitoring stack and benchmarks."""
from pathlib import Path
import argparse
import contextlib
import os
import signal
import shutil
import socket
import subprocess
import sys
import time
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parent
API = ROOT / "backend/src/Api"
FRONTEND = ROOT / "frontend"
RESULTS = ROOT / "benchmark-results"
NPM = "npm.cmd" if os.name == "nt" else "npm"


def verify_source(**kwargs):
    try:
        from scripts.verify import verify
    except ModuleNotFoundError:
        print("Missing verification tool: scripts/verify.py. Copy it from the matching revision or explicitly use --skip-verify.")
        return False
    return verify(**kwargs)


def checked(args, cwd=ROOT):
    subprocess.run(args, cwd=cwd, check=True)


def setup():
    for name in ("uv", "dotnet", NPM, "node"):
        if not shutil.which(name):
            raise RuntimeError(f"Missing prerequisite: {name}")
    checked(["uv", "sync", "--locked"])
    checked([NPM, "install"], FRONTEND)
    build()


def build():
    checked(["dotnet", "build", "backend/src/Api/Monitoring.Api.csproj", "-c", "Release"])


def assert_free(port):
    with socket.socket() as sock:
        sock.settimeout(.5)
        if sock.connect_ex(("127.0.0.1", port)) == 0:
            raise RuntimeError(f"Port {port} is already in use")


def stop(process):
    if process.poll() is not None:
        return
    try:
        if os.name == "nt":
            process.send_signal(signal.CTRL_BREAK_EVENT)
        else:
            os.killpg(process.pid, signal.SIGINT)
        process.wait(timeout=8)
    except (OSError, subprocess.TimeoutExpired):
        if os.name == "nt":
            subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        else:
            with contextlib.suppress(ProcessLookupError):
                os.killpg(process.pid, signal.SIGKILL)
        process.wait()


def spawn(args, cwd, log, env=None):
    flags = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt" else {"start_new_session": True}
    with log.open("w", encoding="utf-8") as out:
        return subprocess.Popen(args, cwd=cwd, env={**os.environ, **(env or {})},
                                stdout=out, stderr=subprocess.STDOUT, **flags)


def wait_for(check, process, log, timeout=30):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError(f"Process exited ({process.returncode}); see {log}")
        try:
            if check():
                return
        except OSError:
            pass
        time.sleep(.15)
    raise RuntimeError(f"Startup timed out; see {log}")


def ready(url):
    with urlopen(url, timeout=1) as response:
        return response.status == 200


@contextlib.contextmanager
def stack(logdir, config=None, db=None, metrics=None, frontend=True, preview=False):
    assert_free(5080)
    if frontend:
        assert_free(5173)
    logdir.mkdir(parents=True, exist_ok=True)
    with contextlib.ExitStack() as cleanup:
        genlog = logdir / "generator.log"
        env = {"SIMULATOR_CONFIG": str(config)} if config else {}
        writer = spawn([sys.executable, "data-generator/generator.py"], ROOT, genlog, env)
        cleanup.callback(stop, writer)
        wait_for(lambda: "Source ready:" in genlog.read_text(encoding="utf-8", errors="replace"),
                 writer, genlog, timeout=60)
        for line in genlog.read_text(encoding="utf-8", errors="replace").splitlines():
            if line.startswith("WARNING:"):
                print(line, flush=True)
        apilog = logdir / "backend.log"
        args = ["dotnet", str(API / "bin/Release/net10.0/Monitoring.Api.dll"),
                "--urls", "http://127.0.0.1:5080"]
        if db:
            args += ["--DataSource:Sqlite:DatabasePath", str(db)]
        api = spawn(args, API, apilog, {"Benchmark__MetricsPath": str(metrics)} if metrics else {})
        cleanup.callback(stop, api)
        wait_for(lambda: ready("http://127.0.0.1:5080/health/ready"), api, apilog)
        ui = None
        if frontend:
            uilog = logdir / "frontend.log"
            ui = spawn([NPM, "run", "preview" if preview else "dev", "--", "--port", "5173", "--strictPort"], FRONTEND, uilog)
            cleanup.callback(stop, ui)
            wait_for(lambda: ready("http://127.0.0.1:5173/"), ui, uilog)
        yield writer, api, ui


def run():
    build()
    logs = ROOT / ".run-logs"
    with stack(logs) as (writer, api, ui):
        print("Algo Monitoring: http://127.0.0.1:5173", flush=True)
        print(f"Logs: {logs}. Ctrl+C stops the complete stack.", flush=True)
        while True:
            for name, process in (("simulator", writer), ("backend", api), ("frontend", ui)):
                if process is not None and process.poll() is not None:
                    if name == "simulator" and process.returncode == 0:
                        print("Simulation completed; stopping stack. Set duration_seconds: 0 for continuous operation.")
                        return
                    raise RuntimeError(f"{name} exited ({process.returncode}); see {logs}")
            time.sleep(.25)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", nargs="?", default="start",
                        choices=("start", "setup", "test", "benchmark", "microbenchmark", "verify"))
    parser.add_argument("profile", nargs="?", help="Benchmark workload profile (benchmark only)")
    parser.add_argument("--skip-verify", action="store_true", help="Explicitly bypass source integrity preflight")
    parser.add_argument("--strict", action="store_true", help="Verify the full repository, including docs, tests and configuration")
    args = parser.parse_args(argv)
    if args.profile is not None and args.command != "benchmark":
        parser.error("profile is valid only with benchmark")
    if args.command == "verify" and args.skip_verify:
        parser.error("verify cannot be combined with --skip-verify")
    if args.skip_verify and args.strict:
        parser.error("--strict cannot be combined with --skip-verify")
    if args.skip_verify:
        print("WARNING: source integrity verification explicitly skipped.", flush=True)
    elif not verify_source(strict=args.strict, command="start" if args.command == "verify" else args.command):
        raise SystemExit(1)
    if args.command == "verify":
        return
    if args.command == "setup":
        setup()
    elif args.command == "start":
        run()
    elif args.command == "test":
        checked(["dotnet", "test", "backend/ExecutionMonitoring.slnx", "-c", "Release"])
        checked([sys.executable, "-m", "unittest", "discover", "-s", "data-generator", "-v"])
        checked([sys.executable, "-m", "unittest", "discover", "-s", "scripts", "-v"])
        checked([NPM, "test"], FRONTEND)
    elif args.command == "benchmark":
        from benchmarks.run_benchmark import benchmark
        benchmark(args.profile or "smoke")
    elif args.command == "microbenchmark":
        checked(["dotnet", "run", "-c", "Release", "--project", "backend/benchmarks", "--", "--filter", "*"])


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("Stopped.")
