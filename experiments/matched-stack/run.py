"""Benchmark entrypoint. Setup/build via bootstrap.py; run independently after setup."""
import asyncio
import functools
import hashlib
import http.server
import json
import os
import subprocess
import sys
import threading
from pathlib import Path
from importlib.metadata import version
from playwright.async_api import async_playwright
from report import atomic_json, write_report
from harness.constants import HERE, ROOT, STACKS, RATES, UI, STEP, MARKET_OPEN
from harness.config import parse_args
from harness.workload import make_fixture, measured_count
from harness.validation import oracle, sparse_oracle
from harness.trial import trial
# Compatibility exports for the existing parity and unit tests.
from harness.metrics import dist
from harness.clock import clock_quality, browser_clock_probe
from harness.failures import classify_failure_phases, retain_incomplete

def source_revision():
    """Identify the exact checked-out or extracted source without requiring Git on office machines."""
    explicit = os.environ.get("BENCHMARK_SOURCE_REVISION")
    if explicit:
        return explicit
    manifest = ROOT / "bundle-manifest.json"
    if manifest.exists():
        return json.loads(manifest.read_text(encoding="utf-8"))["source_revision"]
    return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()

class Quiet(http.server.SimpleHTTPRequestHandler):
    # Suppress static UI server access logging during measurements.
    def log_message(self,*args):pass

# Generate each fixture once, rotate stack order, retain every result and update the report.
async def main(args):
    out = Path(args.output).resolve()
    out.mkdir(parents=True, exist_ok=False)
    print(f"Benchmark results: {out}", flush=True)
    server=http.server.ThreadingHTTPServer(("127.0.0.1",UI),functools.partial(Quiet,directory=str(HERE/"ui-dist")))
    threading.Thread(target=server.serve_forever,daemon=True).start()
    summary=dict(method="matched three-stack replay",ui_revision="ag-grid-32.3.3-async25",measurement_revision="phase-clock-v5-local-calibration",commit=source_revision(),python=sys.version,dotnet=subprocess.check_output(["dotnet","--version"],text=True).strip(),
                 platform=sys.platform,logical_cpus=os.cpu_count(),total_trials=len(args.profiles)*len(args.sessions)*args.repetitions*len(STACKS),results=[])
    # Record resolved dependency versions and the exact local lock, outside measured work.
    summary["python_packages"] = {name: version(name) for name in
                                  ("fastapi", "uvicorn", "websockets", "playwright", "psutil")}
    lock_path = ROOT / "uv.lock"
    summary["uv_lock_sha256"] = hashlib.sha256(lock_path.read_bytes()).hexdigest() if lock_path.exists() else None
    live=dict(phase="starting",total_trials=summary["total_trials"],samples=[])
    atomic_json(out/"summary.json",summary)
    atomic_json(out/"live.json",live)
    if args.parity_report:
        atomic_json(out/"parity-report.json",json.loads(Path(args.parity_report).read_text()))
    try:
        async with async_playwright() as pw:
            for profile in args.profiles:
                for sessions in args.sessions:
                    if args.browsers>sessions:raise ValueError("browser count exceeds sessions")
                    for rep in range(args.repetitions):
                        seed=args.seed+rep
                        fixture=make_fixture(profile,seed,args.warmup,args.seconds,
                            args.recovery if profile=="burst" else 0,args.exception_rate,
                            opening_burst_orders=args.opening_burst_orders, opening_burst_ms=args.opening_burst_ms,
                            rate_profile=args.rate_profile)
                        content=json.dumps(fixture,sort_keys=True,separators=(",",":")).encode()
                        fingerprint=hashlib.sha256(content).hexdigest()
                        case=out/f"{profile}-{sessions}-r{rep+1}";case.mkdir()
                        (case/"fixture.json").write_bytes(content)
                        states,final,rows_at=(sparse_oracle(fixture) if profile==MARKET_OPEN else oracle(fixture))
                        order=STACKS[rep%3:]+STACKS[:rep%3]
                        for stack in order:
                            print(f"Trial {len(summary['results'])+1}/{summary['total_trials']}: {profile}, {sessions} sessions, {stack}", flush=True)
                            live.update(phase="connecting",stack=stack,profile=profile,seed=seed,sessions=sessions,samples=[])
                            atomic_json(out/"live.json",live)
                            try:
                                result=await trial(stack,fixture,fingerprint,sessions,args.browsers,args.poll_ms,case/stack,pw,states,final,rows_at,live if args.monitor else None,args.raw_samples)
                            except BaseException as exc:
                                result=dict(stack=stack,profile=profile,seed=seed,fixture_sha256=fingerprint,
                                    sessions=sessions,browsers=args.browsers,poll_ms=args.poll_ms,
                                    measured_seconds=args.seconds,offered_per_minute=measured_count(fixture)*60/args.seconds, expected_count=measured_count(fixture),
                                    correct=False,status="incomplete",error_type=type(exc).__name__)
                                retain_incomplete(case/stack,summary,out,result)
                                raise
                            summary["results"].append(result)
                            atomic_json(out/"summary.json",summary)
                            live["phase"]="trial complete";atomic_json(out/"live.json",live)
                            write_report(out)
        live["phase"]="complete" if all(r["correct"] for r in summary["results"]) else "failed correctness"
    except BaseException as exc:
        live["phase"]="interrupted";live["error"]=str(exc)
        raise
    finally:
        atomic_json(out/"live.json",live);write_report(out)
        server.shutdown();server.server_close()
    if not all(r["correct"] for r in summary["results"]):raise SystemExit("Correctness gates failed; inspect reports")

if __name__ == "__main__":
    asyncio.run(main(parse_args()))
