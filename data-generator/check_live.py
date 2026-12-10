"""CI smoke test: continuous writer and default-path API read the same disposable DB."""
from pathlib import Path
from contextlib import ExitStack
import json
import os
import subprocess
import tempfile
import time
from urllib.request import urlopen
import sys

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "demo.db"


def stop(process):
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()


def snapshot():
    with urlopen("http://127.0.0.1:5080/api/monitoring/snapshot", timeout=2) as response:
        return json.load(response)


def main():
    # CI invokes this in a fresh checkout. Refuse to touch an existing local DB.
    if DB.exists():
        raise RuntimeError("CI smoke test requires a fresh demo.db path")
    with tempfile.TemporaryDirectory() as tmp, ExitStack() as cleanup:
        config = Path(tmp) / "config.yaml"
        config.write_text("""database:
  path: """ + json.dumps(str(DB)) + """
  reset_existing: false
simulation:
  duration_seconds: 30
  batch_interval_ms: 100
targets:
  initial_count: 8
  arrivals_per_second: 4
schedule:
  points_per_target: 4
  interval_ms: 200
workorders:
  target_rate_per_second: 50
  children_per_schedule: 2
  early_max_ms: 0
  late_probability: 0
  missing_probability: 0.5
  visibility_delay_ms: 100
""")
        writer = subprocess.Popen([sys.executable, "data-generator/generator.py"], cwd=ROOT,
                                  env={**os.environ, "SIMULATOR_CONFIG": str(config)})
        cleanup.callback(stop, writer)
        until = time.monotonic() + 10
        while not DB.exists() and time.monotonic() < until and writer.poll() is None:
            time.sleep(.1)
        if not DB.exists():
            raise RuntimeError("Simulator did not create default database")
        api = subprocess.Popen(["dotnet", "run", "--project", "backend/src/Api", "--no-build",
                                "-c", "Release", "--", "--urls", "http://127.0.0.1:5080"], cwd=ROOT)
        cleanup.callback(stop, api)
        first = None
        until = time.monotonic() + 20
        while time.monotonic() < until and writer.poll() is None and api.poll() is None:
            try:
                value = snapshot()
                if first is None:
                    first = value
                if (len(value["orders"]) > len(first["orders"]) and
                    value["sourceAsOf"] > first["sourceAsOf"] and
                    any(r["generatedQuantity"] > 0 for r in value["orders"]) and
                    any(a["ruleId"] == "schedule-shortfall" for a in value["alerts"])):
                    dashboard = value["dashboard"]
                    assert dashboard["active"] is None
                    assert dashboard["generationPending"] == sum(r["generatedQuantity"] < r["quantity"] for r in value["orders"])
                    print("Continuous source + default API path + schedule shortfall + pending generation verified", flush=True)
                    return
            except (OSError, ValueError):
                pass
            time.sleep(.2)
        raise RuntimeError("Continuous source smoke test did not see new targets, generated quantity and schedule-shortfall alerts")


if __name__ == "__main__":
    main()
