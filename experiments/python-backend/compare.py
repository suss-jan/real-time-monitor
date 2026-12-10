"""Paired, deterministic synthetic replay: actual .NET service vs Python/FastAPI.
Run on Linux with both runtimes. One service at a time; no production data.
"""
import asyncio
from collections import defaultdict
from contextlib import closing, suppress
from dataclasses import replace
from datetime import datetime, timedelta, timezone
import json
import math
import os
from pathlib import Path
import platform
import sqlite3
import subprocess
import sys
import time
from urllib.request import urlopen
import websockets

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
GEN = ROOT / "data-generator"
sys.path.insert(0,str(GEN))
from config import load_config
from generator import Simulation
from scheduler import stamp

SCHEMA = (GEN/"schema.sql").read_text()
API = ROOT/"backend/src/Api"
OUT = ROOT/"benchmark-results/compare"
SESSION = "fictional-session-comparison"
BASE = datetime(2030,1,2,tzinfo=timezone.utc)
TABLES = ("target","expected_schedule","work_order")
PORT = 5080
URL = f"http://127.0.0.1:{PORT}"
STEP = 100
WARM = 2
MEASURE = 8
DRAIN = 2
CLIENTS = 2
PROFILES = {"smoke":(40,30,3),"standard":(200,200,15),"stress":(600,400,40)}


def distribution(values):
    if not values:
        return dict(samples=0,p50=None,p95=None,p99=None,max=None)
    s=sorted(values)
    return dict(samples=len(s),p50=round(s[math.ceil(.5*len(s))-1],3),
                p95=round(s[math.ceil(.95*len(s))-1],3),p99=round(s[math.ceil(.99*len(s))-1],3),
                max=round(s[-1],3))


def initial_db(db):
    db.executescript(SCHEMA)
    db.execute("INSERT INTO source_clock VALUES (?,?,0)",(SESSION,stamp(BASE)))
    db.commit()


def fixture(profile):
    rate,initial,arrivals=profile
    c=load_config(GEN/"config.yaml")
    c=replace(c,simulation=replace(c.simulation,seed=42,batch_interval_ms=STEP),
              targets=replace(c.targets,initial_count=initial,arrivals_per_second=arrivals),
              schedule=replace(c.schedule,points_per_target=10,interval_ms=200),
              workorders=replace(c.workorders,target_rate_per_second=rate,children_per_schedule=2,
                                 early_max_ms=0,late_probability=.1,late_max_ms=500,
                                 missing_probability=0,visibility_delay_ms=100),
              market_data=replace(c.market_data,enabled=False))
    batches=[]
    offsets=dict.fromkeys(TABLES,0)
    with closing(sqlite3.connect(":memory:")) as db:
        initial_db(db)
        sim=Simulation(c,db,SESSION)
        for tick in range(0,(WARM+MEASURE+DRAIN)*1000+1,STEP):
            now=BASE+timedelta(milliseconds=tick)
            sim.tick(tick,max(0,tick-STEP),now,initial=tick==0)
            batch={}
            for table in TABLES:
                rows=db.execute(f"SELECT rowid,* FROM {table} WHERE rowid>? ORDER BY rowid",(offsets[table],)).fetchall()
                if rows:
                    offsets[table]=rows[-1][0]
                batch[table]=[r[1:] for r in rows]
            batches.append((tick,stamp(now),batch))
        golden={}
        final=batches[-1][1]
        for target,qty in db.execute("SELECT target_id,qty FROM target"):
            due=db.execute("SELECT COALESCE(SUM(expected_qty),0) FROM expected_schedule WHERE target_id=? AND expected_at<=?",(target,final)).fetchone()[0]
            generated,count=db.execute("SELECT COALESCE(SUM(quantity),0),COUNT(*) FROM work_order WHERE target_id=? AND generated_at<=?",(target,final)).fetchone()
            shortfall=100*(due-generated)/qty if due else None
            status="Not evaluated" if not due else "Late" if shortfall>=10 else "On track"
            golden[target]=[due,generated,count,status,shortfall]
    return batches,golden


def commit(db,batch,clock):
    before=time.perf_counter_ns()
    with db:
        for table in TABLES:
            rows=batch[table]
            if rows:
                db.executemany(f"INSERT INTO {table} VALUES ("+",".join("?" for _ in rows[0])+")",rows)
        db.execute("UPDATE source_clock SET as_of=?",(clock,))
    return before


def http(path):
    with urlopen(URL+path,timeout=3) as response:
        payload=response.read()
        return json.loads(payload) if payload else None


async def wait_ready(proc):
    for _ in range(100):
        if proc.poll() is not None:
            raise RuntimeError(f"Backend exited: {proc.returncode}")
        try:
            await asyncio.to_thread(http,"/health/ready")
            return
        except OSError:
            await asyncio.sleep(.1)
    raise RuntimeError("Backend not ready")


def current_sample(pid):
    stat=Path(f"/proc/{pid}/stat").read_text().split(") ",1)[1].split()
    seconds=(int(stat[11])+int(stat[12]))/os.sysconf("SC_CLK_TCK")
    rss=int(next(line.split()[1] for line in Path(f"/proc/{pid}/status").read_text().splitlines() if line.startswith("VmRSS:")))/1024
    return seconds,rss


class Client:
    def __init__(self,kind):
        self.kind=kind
        self.receipts={}
        self.revision=None
        self.session=None
        self.pending=[]
        self.gaps=0
        self.duplicates=0
        self.messages=0
        self.bytes=0
        self.error=None
        self.alert_updates=0

    def apply(self,delta,at):
        if self.revision is None:
            self.pending.append((delta,at))
            return
        if delta["sessionId"]!=self.session or delta["revision"]>self.revision+1:
            self.gaps+=1
        if delta["revision"]<=self.revision:
            self.duplicates+=1
            return
        self.revision=delta["revision"]
        self.messages+=1
        self.bytes+=len(json.dumps(delta,separators=(",",":")).encode())
        self.alert_updates+=len(delta["alerts"])
        for detail in delta["details"]:
            for child in detail["workOrders"]:
                self.receipts.setdefault(child["workOrderId"],at)

    async def receive(self):
        try:
            async for raw in self.ws:
                at=time.perf_counter_ns()
                if self.kind=="dotnet":
                    for frame in raw.split("\x1e"):
                        if frame:
                            msg=json.loads(frame)
                            if msg.get("type")==1 and msg.get("target")=="MonitoringDelta":
                                self.apply(msg["arguments"][0],at)
                            if msg.get("type")==7:
                                raise RuntimeError(f"SignalR closed: {msg}")
                else:
                    self.apply(json.loads(raw),at)
        except asyncio.CancelledError:
            raise
        except Exception as ex:
            self.error=str(ex)

    async def start(self):
        path="/hubs/monitoring" if self.kind=="dotnet" else "/ws/monitoring"
        self.ws=await websockets.connect(f"ws://127.0.0.1:{PORT}"+path,compression=None,max_size=None)
        if self.kind=="dotnet":
            await self.ws.send('{"protocol":"json","version":1}\x1e')
            reply=await asyncio.wait_for(self.ws.recv(),3)
            # The first frame is the handshake; it may share a message with invocations.
            frames=reply.split("\x1e")
            handshake=json.loads(frames[0])
            if handshake.get("error"):
                raise RuntimeError(str(handshake))
            for frame in frames[1:]:
                if frame:
                    msg=json.loads(frame)
                    if msg.get("type")==1 and msg.get("target")=="MonitoringDelta":
                        self.apply(msg["arguments"][0],time.perf_counter_ns())
        self.task=asyncio.create_task(self.receive())
        snapshot=await asyncio.to_thread(http,"/api/monitoring/snapshot")
        self.session,self.revision=snapshot["sessionId"],snapshot["revision"]
        for delta,at in self.pending:
            self.apply(delta,at)
        self.pending=[]

    async def stop(self):
        self.task.cancel()
        await asyncio.gather(self.task,return_exceptions=True)
        await self.ws.close()


def check_snapshot(snapshot,golden):
    errors=[]
    rows={r["targetId"]:r for r in snapshot["orders"]}
    if set(rows)!=set(golden):
        errors.append("Parent identity set differs")
    for target,expected in golden.items():
        r=rows.get(target)
        if r is None:
            continue
        actual=[r["expectedQuantity"],r["generatedQuantity"],r["childCount"],r["monitoringStatus"],r["shortfallPp"]]
        if actual[:4]!=expected[:4] or (actual[4] is None)!=(expected[4] is None) or (actual[4] is not None and not math.isclose(actual[4],expected[4],abs_tol=1e-9)):
            errors.append(f"Target {target}: {actual} != {expected}")
    late={k for k,v in golden.items() if v[3]=="Late"}
    opened={a["targetId"] for a in snapshot["alerts"] if a["ruleId"]=="schedule-shortfall" and a["state"]=="Open"}
    if late!=opened or snapshot["dashboard"]["late"]!=len(late):
        errors.append("Open alert/late set differs from independent fixture")
    if snapshot["dashboard"]["total"]!=len(golden):
        errors.append("Dashboard total differs")
    return errors


async def trial(kind,name,batches,golden):
    folder=OUT/name/kind
    folder.mkdir(parents=True,exist_ok=True)
    dbpath=folder/"source.db"
    if dbpath.exists():
        raise FileExistsError(dbpath)
    metrics_path=folder/"metrics.json"
    env=dict(os.environ)
    if kind=="dotnet":
        cmd=["dotnet",str(API/"bin/Release/net10.0/Monitoring.Api.dll"),"--urls",URL,
             "--DataSource:Sqlite:DatabasePath",str(dbpath)]
        cwd=API
        env["Benchmark__MetricsPath"]=str(metrics_path)
    else:
        cmd=[sys.executable,"-m","uvicorn","app:app","--host","127.0.0.1","--port",str(PORT),"--no-access-log"]
        cwd=HERE
        env.update(PY_MONITOR_DB=str(dbpath),PY_MONITOR_METRICS=str(metrics_path))
    clients=[]
    sent={}
    rss=[]
    write_lags=[]
    result=None
    with closing(sqlite3.connect(dbpath)) as db, (folder/"backend.log").open("w") as log:
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("PRAGMA synchronous=NORMAL")
        initial_db(db)
        commit(db,batches[0][2],batches[0][1])
        proc=subprocess.Popen(cmd,cwd=cwd,env=env,stdout=log,stderr=subprocess.STDOUT)
        try:
            await wait_ready(proc)
            for _ in range(CLIENTS):
                client=Client(kind)
                await client.start()
                clients.append(client)
            started=time.perf_counter()
            start_wall=end_wall=0
            cpu0=cpu1=0
            for tick,clock,batch in batches[1:]:
                deadline=started+tick/1000
                await asyncio.sleep(max(0,deadline-time.perf_counter()))
                measured=WARM*1000 < tick <= (WARM+MEASURE)*1000
                if tick==WARM*1000+STEP:
                    start_wall=time.time()*1000
                    cpu0,r=current_sample(proc.pid)
                    rss.append(r)
                at=commit(db,batch,clock)
                if measured:
                    write_lags.append(max(0,(time.perf_counter()-deadline)*1000))
                    sent.update((row[0],at) for row in batch["work_order"])
                    if tick%200==0:
                        _,r=current_sample(proc.pid)
                        rss.append(r)
                if tick==(WARM+MEASURE)*1000:
                    end_wall=time.time()*1000
                    cpu1,r=current_sample(proc.pid)
                    rss.append(r)
            # Wait until backend has applied the final source clock, not merely HTTP ready.
            final=None
            for _ in range(30):
                final=await asyncio.to_thread(http,"/api/monitoring/snapshot")
                if datetime.fromisoformat(final["sourceAsOf"].replace("Z","+00:00"))==datetime.fromisoformat(batches[-1][1].replace("Z","+00:00")):
                    break
                await asyncio.sleep(.1)
            else:
                raise RuntimeError("Final source clock not applied")
            await asyncio.sleep(.3)
            errors=check_snapshot(final,golden)
            observations=[]
            for c in clients:
                times=[(c.receipts[key]-at)/1e6 for key,at in sent.items() if key in c.receipts]
                observations.append(dict(received=len(times),missing=len(sent)-len(times),gaps=c.gaps,
                    duplicates=c.duplicates,client_error=c.error,latency_ms=distribution(times),
                    alert_updates_whole_trial=c.alert_updates))
            result=dict(backend=kind,profile=name,committed=len(sent),achieved_per_second=len(sent)/MEASURE,
                        target_count=len(golden),client_count=CLIENTS,client_metrics=observations,
                        final_snapshot_errors=errors[:20],final_snapshot_error_count=len(errors),
                        correct=bool(sent) and not errors and all(not c["missing"] and not c["gaps"] and not c["client_error"] for c in observations),
                        cpu_percent_one_core=round(100*(cpu1-cpu0)/MEASURE,2),
                        peak_sampled_rss_mib=round(max(rss),2),writer_lag_ms=distribution(write_lags),
                        measurement_start_ms=start_wall,measurement_end_ms=end_wall)
        finally:
            for client in clients:
                await client.stop()
            proc.terminate()
            try:
                proc.wait(timeout=15)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
    if not metrics_path.exists():
        raise RuntimeError(f"{kind} metrics missing")
    raw=json.loads(metrics_path.read_text())
    lo,hi=result.pop("measurement_start_ms"),result.pop("measurement_end_ms")
    if kind=="dotnet":
        points=defaultdict(list)
        for row in raw:
            if lo<=row["at"]<=hi:
                points[row["name"]].append(row["value"])
        result.update(query_ms=distribution(points["monitor.source.poll.duration"]),
                      apply_ms=distribution(points["monitor.state.apply.duration"]),
                      rows_retrieved=int(sum(points["monitor.source.rows"])),
                      failure_count=int(sum(points["monitor.failures"])),
                      failed_publication_count=int(sum(points["monitor.publication.failed.revisions"])),
                      max_sampled_queue=max(points["monitor.publication.queue.depth"],default=None))
        result["correct"] &= not result["failure_count"] and not result["failed_publication_count"]
    else:
        points=[r for r in raw if lo<=r["at"]<=hi]
        result.update(query_ms=distribution([r["query"] for r in points]),
                      apply_ms=distribution([r["apply"] for r in points]),
                      rows_retrieved=sum(r["rows"] for r in points),
                      max_sampled_queue=max((r["depth"] for r in points),default=None))
    (folder/"report.json").write_text(json.dumps(result,indent=2))
    print("TRIAL "+json.dumps(result,separators=(",",":")),flush=True)
    return result


async def main():
    OUT.mkdir(parents=True,exist_ok=True)
    cases=sys.argv[1:] or list(PROFILES)
    report=dict(method="identical deterministic base-mode replay; .NET SignalR vs Python WebSocket",
                warmup_seconds=WARM,measured_seconds=MEASURE,drain_seconds=DRAIN,
                host=platform.platform(),cpu_count=os.cpu_count(),python=sys.version,
                dotnet=subprocess.check_output(["dotnet","--version"],text=True).strip(),
                commit=subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip(),
                results=[])
    for i,name in enumerate(cases):
        batches,golden=fixture(PROFILES[name])
        # Alternate order to reduce systematic first-run bias.
        for kind in ("dotnet","python") if i%2==0 else ("python","dotnet"):
            report["results"].append(await trial(kind,name,batches,golden))
            (OUT/"comparison.json").write_text(json.dumps(report,indent=2))
    print("COMPARISON "+json.dumps(report,separators=(",",":")),flush=True)
    if not all(r["correct"] and r["query_ms"]["samples"] and r["apply_ms"]["samples"] for r in report["results"]):
        raise SystemExit("Correctness or instrumentation gate failed")


if __name__=="__main__":
    asyncio.run(main())
