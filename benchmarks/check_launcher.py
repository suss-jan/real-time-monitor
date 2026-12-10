"""Root-launcher smoke: verify actual default stack starts and shuts down twice."""
from pathlib import Path
import sys
import time
from urllib.request import urlopen

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from run import ROOT, stack

def main():
    if (ROOT/"demo.db").exists():
        raise RuntimeError("Launcher smoke needs a fresh disposable root DB")
    for _ in range(2):
        with stack(ROOT/".run-logs") as (writer, api, ui):
            with urlopen("http://127.0.0.1:5173/",timeout=5) as r:
                assert "Algo Monitoring" in r.read().decode()
            with urlopen("http://127.0.0.1:5080/api/monitoring/snapshot",timeout=5) as r:
                assert b'"orders"' in r.read()
        assert writer.poll() is not None and api.poll() is not None and ui.poll() is not None
        assert not (ROOT/"demo.db.simulator.lock").exists()
        time.sleep(.5)
    print("Root launcher successfully started, stopped and reset same-path stack twice.")

if __name__ == "__main__":
    main()
