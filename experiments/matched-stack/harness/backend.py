"""Backend startup, HTTP readiness and snapshot requests."""
import asyncio
import json
import os
import sys
import secrets
from urllib.request import urlopen
from .constants import HERE, PORT

# Retrieve the current revision and rows from the running backend.
def snapshot_http():
    with urlopen(f"http://127.0.0.1:{PORT}/snapshot",timeout=5) as r:return json.load(r)

# Wait for a successful first source poll; fail on process exit or readiness timeout.
async def ready(proc):
    for _ in range(150):
        if proc.poll() is not None:raise RuntimeError(f"backend exited {proc.returncode}")
        try:
            with urlopen(f"http://127.0.0.1:{PORT}/health",timeout=.5) as r:
                if json.load(r)["ready"]:return
        except OSError:pass
        await asyncio.sleep(.1)
    raise RuntimeError("readiness timeout")


def backend_command(stack, database_path, metrics_path, poll_interval_ms):
    """Prepare the same loopback environment for either backend/transport."""
    stop_token = secrets.token_hex(32)
    env = dict(os.environ, SOURCE_DB=str(database_path), METRICS_PATH=str(metrics_path),
               POLL_MS=str(poll_interval_ms), BENCHMARK_STOP_TOKEN=stop_token,
               BENCHMARK_PORT=str(PORT), TRANSPORT="signalr" if stack.endswith("signalr") else "ws",
               DOTNET_HOSTBUILDER__RELOADCONFIGONCHANGE="false")
    if stack == "python-ws":
        command = [sys.executable, str(HERE / "python/app.py")]
        directory = HERE / "python"
    else:
        command = ["dotnet", str(HERE / "dotnet/bin/Release/net10.0/Matched.dll"),
                   "--urls", f"http://127.0.0.1:{PORT}"]
        directory = HERE / "dotnet"
    return command, directory, env, stop_token
