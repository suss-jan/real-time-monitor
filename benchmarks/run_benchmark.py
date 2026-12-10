"""Measure continuous source throughput, revision correctness and SignalR receipt latency."""
from datetime import datetime, timezone
from pathlib import Path
import json
import math
import platform
import sqlite3
import subprocess
import sys
import time
import uuid
import yaml

# run.py is the root entry point; importing these definitions does not start anything.
from run import ROOT, RESULTS, FRONTEND, NPM, build, stack, spawn, stop, checked


def percentile(values, q):
    if not values:
        return None
    return round(sorted(values)[max(0, math.ceil(q*len(values))-1)], 3)


def distribution(values):
    return {"samples":len(values), "p50":percentile(values,.5), "p95":percentile(values,.95),
            "p99":percentile(values,.99), "max":round(max(values),3) if values else None}


def epoch_ms(value):
    return datetime.fromisoformat(value.replace("Z","+00:00")).timestamp()*1000


def summarize(db, raw, profile):
    start, end = raw["start"], raw["end"]
    with sqlite3.connect(db) as conn:
        facts = {key: epoch_ms(available) for key, available in
                 conn.execute("SELECT workorder_id, available_at FROM work_order")
                 if start <= epoch_ms(available) < end}
    clients = []
    for c in raw["clients"]:
        latencies = [c["first"][key]-at for key, at in facts.items() if key in c["first"]]
        clients.append({"index":c["index"],"received":len(latencies),
                        "missing":len(facts)-len(latencies),"revision_gaps":c["gaps"],
                        "duplicate_revisions":c["duplicates"],"disconnected":c["closed"],
                        "messages":c["messages"],"reserialized_payload_bytes":c["payloadBytes"],
                        "alert_updates":c["alertUpdates"],"receipt_latency_ms":distribution(latencies)})
    requested = profile["seconds"]*profile["workorders_per_second"]
    return {"requested_rate":profile["workorders_per_second"],
            "committed_in_window":len(facts),"committed_per_second":round(len(facts)/profile["seconds"],2),
            "achieved_rate_ratio":round(len(facts)/requested,3),
            "clients":clients,
            "correctness_pass":bool(facts) and all(not c["missing"] and not c["revision_gaps"] and
                                                   not c["disconnected"] for c in clients)}


def metrics_summary(path, start, end):
    if not path.exists():
        return {"error":"Backend metrics file not produced"}
    raw = json.loads(path.read_text(encoding="utf-8"))
    grouped = {}
    for point in raw:
        if start <= point["at"] < end:
            grouped.setdefault(point["name"],[]).append(point["value"])
    summary = {}
    for name, values in grouped.items():
        if name in ("monitor.source.rows","monitor.source.incremental.rows","monitor.source.full.rows","monitor.changed.rows","monitor.failures","monitor.publication.failed.revisions"):
            summary[name] = {"sum":sum(values),"samples":len(values)}
        elif name.endswith(".total") or name.endswith(".allocated_total.bytes"):
            summary[name] = {"first":values[0],"last":values[-1],"delta":values[-1]-values[0],"samples":len(values)}
        else:
            summary[name] = distribution(values)
    return summary


def browser_summary(db, path):
    samples=json.loads(path.read_text())
    with sqlite3.connect(db) as conn:
        created = {key:epoch_ms(at) for key,at in conn.execute("SELECT target_id, created_at FROM target")}
    values=[s["visibleAt"]-created[s["targetId"]] for s in samples if s["targetId"] in created]
    if len(values)!=len(samples) or not values or min(values)<0:
        raise RuntimeError("Browser probe did not match newly created source targets")
    return {"source_target_to_visible_dom_ms":distribution(values),"observations":samples}


def benchmark(name):
    profiles = yaml.safe_load((ROOT/"benchmarks/profiles.yaml").read_text())
    if name not in profiles:
        raise ValueError(f"Unknown profile {name}; choose {', '.join(profiles)}")
    p = profiles[name]
    for key in ("seconds","clients","workorders_per_second","initial_targets","batch_ms"):
        if type(p[key]) is not int or p[key] <= 0:
            raise ValueError(f"Invalid profile value: {key}")
    for key in ("warmup_seconds","drain_seconds","target_arrivals_per_second"):
        if type(p[key]) is not int or p[key] < 0:
            raise ValueError(f"Invalid profile value: {key}")
    build()
    folder = RESULTS/(datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")+"-"+name+"-"+uuid.uuid4().hex[:6])
    folder.mkdir(parents=True)
    db, config, metrics, clientfile = (folder/n for n in ("source.db","config.yaml","metrics.json","clients.json"))
    workload = yaml.safe_load((ROOT/"data-generator/config.yaml").read_text())
    workload.update(database={"path":str(db),"reset_existing":False},
                    simulation={"seed":42,"duration_seconds":0,"batch_interval_ms":p["batch_ms"]})
    workload["targets"].update(initial_count=p["initial_targets"],arrivals_per_second=p["target_arrivals_per_second"])
    workload["schedule"].update(points_per_target=10,interval_ms=200)
    workload["workorders"].update(target_rate_per_second=p["workorders_per_second"],children_per_schedule=2,
                                  early_max_ms=0,late_probability=.1,late_max_ms=500,
                                  missing_probability=0,visibility_delay_ms=100)
    workload["market_data"]["enabled"]=False
    config.write_text(yaml.safe_dump(workload),encoding="utf-8")
    browser_samples = p.get("browser_samples",0)
    if browser_samples:
        checked([NPM,"run","build"], FRONTEND)
    with stack(folder,config=config,db=db,metrics=metrics,frontend=bool(browser_samples),
               preview=bool(browser_samples)) as (writer,api,_):
        browser = None
        try:
            if browser_samples:
                browser = spawn(["node","benchmarks/browser.mjs",str(folder/"browser.json"),str(browser_samples)],
                                FRONTEND,folder/"browser.log")
            subprocess.run(["node","benchmarks/clients.mjs",str(clientfile),str(p["clients"]),
                            str(p["warmup_seconds"]),str(p["seconds"]),str(p["drain_seconds"])],
                           cwd=FRONTEND,check=True,timeout=p["warmup_seconds"]+p["seconds"]+p["drain_seconds"]+45)
            if browser and browser.wait(timeout=30)!=0:
                raise RuntimeError("Browser probe failed; see browser.log")
            if writer.poll() is not None or api.poll() is not None:
                raise RuntimeError("Source or API exited during benchmark")
        finally:
            if browser:
                stop(browser)
    raw=json.loads(clientfile.read_text())
    report=summarize(db,raw,p)
    report["backend_metrics"]=metrics_summary(metrics,raw["start"],raw["end"])
    if browser_samples:
        report["browser"]=browser_summary(db,folder/"browser.json")
    counters=report["backend_metrics"]
    report["source_rows_per_committed_workorder"]=round(counters.get("monitor.source.rows",{}).get("sum",0)/max(1,report["committed_in_window"]),2)
    report["backend_failure_count"]=counters.get("monitor.failures",{}).get("sum",0)
    report["failed_publication_revisions"]=counters.get("monitor.publication.failed.revisions",{}).get("sum",0)
    report["profile"]=p
    report["host"]={"platform":platform.platform(),"python":platform.python_version(),
                    "dotnet":subprocess.check_output(["dotnet","--version"],text=True).strip(),
                    "node":subprocess.check_output(["node","--version"],text=True).strip()}
    try:
        report["commit"]=subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip()
    except (OSError,subprocess.CalledProcessError):
        report["commit"]="unknown"
    (folder/"report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    print(json.dumps(report,indent=2),flush=True)
    print(f"Report: {folder/'report.json'}",flush=True)
    if not report["correctness_pass"] or "error" in report["backend_metrics"] or report["failed_publication_revisions"] or report["backend_failure_count"]:
        raise SystemExit("Benchmark correctness or telemetry check failed; inspect report/logs")
