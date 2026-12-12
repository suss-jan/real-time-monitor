"""Offline HTML report and optional read-only live viewer (loopback only)."""
import argparse
import json
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from harness.clock import BrowserCalibration, STEP_ALLOWANCE_MS, DRIFT_PPM

TEMPLATE=Path(__file__).with_name("report.html")

# Replace a JSON file atomically so live viewers never read a partial write.
def atomic_json(path,value):
    tmp=path.with_suffix(path.suffix+".tmp")
    tmp.write_text(json.dumps(value,indent=2),encoding="utf-8")
    tmp.replace(path)

# Read the current run summary, progress and optional parity evidence.
def state(folder):
    # Read one report input, falling back only when absent.
    def read(name,default):
        p=folder/name
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else default
    summary=read("summary.json",{"results":[]})
    return {"summary":summary, "clock_diagnostics":clock_diagnostics(summary),
            "live":read("live.json",{}),
            "parity":read("parity-report.json",[])}

def clock_diagnostics(summary):
    """Explain the existing calibration gate from retained probes; never repair measurements."""
    diagnostics=[]
    for result in summary.get("results",[]):
        for index, raw in enumerate(result.get("browser_clock_offset_probes",[])):
            calibration=BrowserCalibration(raw)
            rejected=[]
            start=result.get("measurement_start_epoch_ms",0)
            for a,b in zip(calibration.points,calibration.points[1:]):
                elapsed=b["browser_ms"]-a["browser_ms"]
                separation=max(0,b["lower_ms"]-a["upper_ms"],a["lower_ms"]-b["upper_ms"])
                allowance=STEP_ALLOWANCE_MS+max(0,elapsed)*DRIFT_PPM/1e6
                if separation>allowance:
                    rejected.append(dict(elapsed_s=(b["host_mid_ms"]-start)/1000,
                                         separation_ms=separation,allowance_ms=allowance))
            diagnostics.append(dict(stack=result["stack"],seed=result.get("seed"),
                profile=result.get("profile"),sessions=result.get("sessions"),poll_ms=result.get("poll_ms"),
                browser=index,status=calibration.status,rejected_intervals=rejected,
                samples=[dict(elapsed_s=(p["host_mid_ms"]-start)/1000,offset_ms=p["offset_ms"])
                         for p in calibration.points]))
    return diagnostics

# Embed escaped report data in the standalone HTML template.
def html_report(data,live=False):
    payload=json.dumps(data,allow_nan=False).replace("<","\\u003c").replace(">","\\u003e").replace("&","\\u0026")
    return TEMPLATE.read_text(encoding="utf-8").replace("__DATA__",payload).replace("__LIVE__",str(live).lower())

# Write the current offline report atomically and return its path.
def write_report(folder):
    folder=Path(folder)
    target=folder/"report.html"
    tmp=target.with_suffix(".html.tmp")
    tmp.write_text(html_report(state(folder)),encoding="utf-8")
    tmp.replace(target)
    return target

# Serve only report/state on loopback; never expose arbitrary files.
def serve(folder,port):
    class Handler(BaseHTTPRequestHandler):
        # Return the report or state JSON; reject any other route.
        def do_GET(self):
            path=self.path.split("?",1)[0]
            if path=="/":
                body=html_report(state(folder),live=True).encode()
                kind="text/html; charset=utf-8"
            elif path=="/state.json":
                body=json.dumps(state(folder),allow_nan=False).encode()
                kind="application/json; charset=utf-8"
            else:
                self.send_error(404);return
            self.send_response(200)
            self.send_header("Content-Type",kind)
            self.send_header("Cache-Control","no-store")
            self.send_header("Content-Length",str(len(body)))
            self.end_headers();self.wfile.write(body)
        # Suppress viewer access logs.
        def log_message(self,*args):pass
    print(f"Read-only benchmark viewer: http://127.0.0.1:{port}/\nResults: {folder}",flush=True)
    with ThreadingHTTPServer(("127.0.0.1",port),Handler) as server:
        try:server.serve_forever()
        except KeyboardInterrupt:pass

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--results",type=Path,required=True)
    parser.add_argument("--serve",action="store_true")
    parser.add_argument("--port",type=int,default=5190)
    args=parser.parse_args()
    folder=args.results.resolve()
    if args.serve:serve(folder,args.port)
    else:
        if not (folder/"summary.json").exists():parser.error("summary.json not found")
        print(write_report(folder))
