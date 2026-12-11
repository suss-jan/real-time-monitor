"""Reproducible three-stack sequential benchmark. Run from any directory (macOS/Linux).
The browser UI must be built first. Results/fixtures are local, never uploaded by this script.
"""
import argparse, asyncio, functools, gzip, hashlib, http.server, json, math, os, random, secrets, signal, sqlite3, statistics, subprocess, sys, threading, time
from report import atomic_json, write_report
from contextlib import closing, suppress
from pathlib import Path
from urllib.request import Request, urlopen
import psutil
import websockets
from playwright.async_api import async_playwright

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
SCHEMA=(HERE/"schema.sql").read_text()
STACKS=("python-ws","dotnet-ws","dotnet-signalr")
RATES={"normal":1000,"high":2000,"peak":5000,"burst":10000}
STEP=100
PORT=5080
UI=5188

def now(): return time.time_ns()/1e6

async def browser_clock_probe(page):
    # Bound each round trip; reject a host wall-clock jump inside a sample.
    samples=[]
    for _ in range(7):
        a=now();m=time.perf_counter_ns()/1e6
        try:b=await asyncio.wait_for(page.evaluate("performance.timeOrigin+performance.now()"),1)
        except Exception:return None
        c=now();elapsed=time.perf_counter_ns()/1e6-m
        if c>=a and abs(c-a-elapsed)<=1:
            samples.append(dict(offset_ms=b-(a+c)/2,round_trip_ms=elapsed,lower_ms=b-c,upper_ms=b-a))
    return min(samples,key=lambda s:s["round_trip_ms"],default=None)

def clock_quality(clocks):
    # A diagnostic, not a synchronization guarantee. Missing, wide or mutually
    # inconsistent bounds cannot support a cross-clock ranking.
    points=[];missing=0;unstable=False;max_shift=0
    for clock in clocks:
        probes=[clock.get("before"),*(x.get("probe") for x in clock.get("during",[])),clock.get("after")]
        valid=[p for p in probes if isinstance(p,dict) and all(isinstance(p.get(k),(int,float)) and math.isfinite(p[k])
               for k in ("offset_ms","round_trip_ms","lower_ms","upper_ms")) and 0<=p["round_trip_ms"] and p["lower_ms"]<=p["upper_ms"]]
        missing+=len(probes)-len(valid)
        points.extend(valid)
        if valid:
            max_shift=max(max_shift,max(p["offset_ms"] for p in valid)-min(p["offset_ms"] for p in valid))
            unstable|=max(p["lower_ms"] for p in valid)>min(p["upper_ms"] for p in valid)
        if not clock.get("during"):missing+=1
    widest=max((p["round_trip_ms"] for p in points),default=None)
    status="unavailable" if missing or not points else "unstable" if unstable else "wide_bounds" if widest>5 else "consistent_bounds"
    return dict(status=status,missing_probes=missing,disjoint_bounds=unstable,max_offset_shift_ms=max_shift if points else None,
                max_round_trip_ms=widest,probe_count=len(points),round_trip_limit_ms=5)

async def sample_during(pages,clocks,tick):
    for index,probe in enumerate(await asyncio.gather(*(browser_clock_probe(p) for p in pages))):
        clocks[index]["during"].append(dict(tick=tick,probe=probe))

def classify_failure_phases(events,start,window_start,window_end,replay_end,teardown_at):
    for event in events:
        at=event["epoch_ms"]
        event["phase"]=("teardown" if event["teardown"] or (teardown_at is not None and at>=teardown_at)
            else "startup" if at<start else "warmup" if at<window_start else "measurement" if at<window_end
            else "recovery" if at<replay_end else "drain")
    return events

def retain_incomplete(folder,summary,out,result):
    # Startup may fail before trial() creates its directory.
    folder.mkdir(parents=True,exist_ok=True)
    try:
        journal=json.loads((folder/"backend.json").read_text())
        result["backend_failure_events"]=journal.get("failure_events",[])
        result["backend_failures"]=journal.get("failures")
    except (OSError,ValueError):pass
    atomic_json(folder/"incomplete.json",result)
    summary["results"].append(result)
    atomic_json(out/"summary.json",summary)

def dist(values):
    s=sorted(values)
    if not s:return dict(n=0,p50=None,p95=None,p99=None,max=None,negative=0)
    return dict(n=len(s),p50=round(s[math.ceil(.5*len(s))-1],3),
                p95=round(s[math.ceil(.95*len(s))-1],3),p99=round(s[math.ceil(.99*len(s))-1],3),
                max=round(s[-1],3),negative=sum(x<0 for x in s))

def make_fixture(profile,seed,warm,measure,recovery,exception_rate):
    rng=random.Random(seed)
    total=(warm+measure+recovery)*1000
    phases=[(0,warm*1000,2000 if profile=="burst" else RATES[profile]),
            (warm*1000,(warm+measure)*1000,RATES[profile]),
            ((warm+measure)*1000,total,2000 if profile=="burst" else RATES[profile])]
    batches=[dict(tick=t,parent=[],schedule=[],child=[]) for t in range(0,total+STEP,STEP)]
    children=[]
    for lo,hi,rate in phases:
        for tick in range(lo+STEP,hi+1,STEP):
            count=rate*(tick-lo)//60000-rate*(tick-lo-STEP)//60000
            children.extend([tick]*count)
    for start in range(0,len(children),20):
        group=children[start:start+20];p=f"T{start//20:07d}"
        qty=[rng.randint(100,1000) for _ in group]
        late=rng.random()<exception_rate
        delay=rng.randrange(500,1600,100) if late else 0
        due=[max(0,t-delay) for t in group]
        parent_tick=max(0,min(due)-STEP)
        b=batches[parent_tick//STEP]
        b["parent"].append([p,sum(qty)])
        for j,(t,d,q) in enumerate(zip(group,due,qty)):
            key=f"{p}-{j:02d}"
            b["schedule"].append([key,p,d,q])
            batches[t//STEP]["child"].append([key,p,t,q])
    return dict(profile=profile,seed=seed,warm=warm,measure=measure,recovery=recovery,
                exception_rate=exception_rate,step=STEP,batches=batches)

def write_batch(db,b):
    with db:
        for table in ("parent","schedule","child"):
            rows=b[table]
            if rows:db.executemany(f"INSERT INTO {table} VALUES ("+",".join("?" for _ in rows[0])+")",rows)
        db.execute("UPDATE clock SET tick=?",(b["tick"],))

def snapshot_http():
    with urlopen(f"http://127.0.0.1:{PORT}/snapshot",timeout=5) as r:return json.load(r)

async def ready(proc):
    for _ in range(150):
        if proc.poll() is not None:raise RuntimeError(f"backend exited {proc.returncode}")
        try:
            with urlopen(f"http://127.0.0.1:{PORT}/health",timeout=.5) as r:
                if json.load(r)["ready"]:return
        except OSError:pass
        await asyncio.sleep(.1)
    raise RuntimeError("readiness timeout")

class Client:
    def __init__(self,stack):
        self.stack=stack;self.events=[];self.pending=[];self.rev=None;self.gaps=0;self.duplicates=0;self.error=None;self.wire_bytes=0
    def accept(self,d,at,wire_bytes=0):
        if self.rev is None:self.pending.append((d,at,wire_bytes));return
        if d["revision"]<=self.rev:self.duplicates+=1;return
        if d["revision"]!=self.rev+1:self.gaps+=1
        self.rev=d["revision"]
        self.events.append(dict(revision=self.rev,tick=d["tick"],at=at,readAt=d["readAt"],readyAt=d["readyAt"],
                                children=d["children"],alerts=d["alerts"],rows=d["rows"],wireBytes=wire_bytes))
    def frames(self,raw,at):
        self.wire_bytes+=len(raw.encode('utf-8'))
        if self.stack=="dotnet-signalr":
            for frame in raw.split("\x1e"):
                if not frame:continue
                msg=json.loads(frame)
                if msg.get("type")==1 and msg.get("target")=="Delta":self.accept(msg["arguments"][0],at,len(frame.encode("utf-8"))+1)
                if msg.get("type")==7:raise RuntimeError("SignalR closed")
        else:self.accept(json.loads(raw),at,len(raw.encode("utf-8")))
    async def read(self):
        try:
            async for raw in self.ws:self.frames(raw,now())
            self.error="closed"
        except asyncio.CancelledError:raise
        except Exception as e:self.error=str(e)
    async def start(self):
        path="/hub" if self.stack=="dotnet-signalr" else "/ws"
        self.ws=await websockets.connect(f"ws://127.0.0.1:{PORT}"+path,compression=None,max_size=None)
        if self.stack=="dotnet-signalr":
            await self.ws.send('{"protocol":"json","version":1}\x1e')
            raw=await asyncio.wait_for(self.ws.recv(),5)
            parts=raw.split("\x1e")
            if json.loads(parts[0]).get("error"):raise RuntimeError(raw)
            if len(parts)>1:self.frames("\x1e".join(parts[1:]),now())
        self.task=asyncio.create_task(self.read())
        snap=await asyncio.to_thread(snapshot_http)
        self.rev=self.initial_revision=snap["revision"];self.initial_tick=snap["tick"]
        for d,at,size in self.pending:self.accept(d,at,size)
        self.pending=[]
    async def stop(self):
        if hasattr(self,"task"):
            self.task.cancel();await asyncio.gather(self.task,return_exceptions=True)
        if hasattr(self,"ws"):await self.ws.close()
    def result(self):
        return dict(events=self.events,gaps=self.gaps,duplicates=self.duplicates,error=self.error,
                    initialRevision=self.initial_revision,initialTick=self.initial_tick,wireBytes=self.wire_bytes)

def oracle(fixture):
    # Independent batch calculation: do not reuse candidate heaps or cached quantities.
    parents={};schedules={};children={};states={};rows_at={}
    for b in fixture["batches"]:
        tick=b["tick"]
        for p,q in b["parent"]:parents[p]=q
        for key,p,d,q in b["schedule"]:schedules.setdefault(p,[]).append((d,q))
        for key,p,d,q in b["child"]:children.setdefault(p,[]).append((d,q))
        opened=set();rows={}
        for p,q in parents.items():
            e=sum(v for d,v in schedules.get(p,[]) if d<=tick)
            g=sum(v for d,v in children.get(p,[]) if d<=tick)
            shortfall=100*(e-g)/q if e else None
            is_open=shortfall is not None and shortfall>=10
            if is_open:opened.add(p)
            rows[p]=dict(id=p,qty=q,expected=e,generated=g,childCount=len(children.get(p,[])),shortfall=shortfall,open=is_open)
        states[tick]=opened;rows_at[tick]=rows
    final={}
    last=fixture["batches"][-1]["tick"]
    for p,q in parents.items():
        e=sum(v for d,v in schedules.get(p,[]) if d<=last)
        g=sum(v for d,v in children.get(p,[]) if d<=last)
        final[p]=dict(id=p,qty=q,expected=e,generated=g,childCount=len(children.get(p,[])),
                      shortfall=100*(e-g)/q if e else None,open=p in states[last])
    return states,final,rows_at

def compare_rows(actual,expected):
    count=len(actual)
    actual={r["id"]:r for r in actual}
    if count!=len(actual) or set(actual)!=set(expected):return False
    for k,r in actual.items():
        e=expected[k]
        if any(r[n]!=e[n] for n in ("qty","expected","generated","childCount","open")):return False
        if (r["shortfall"] is None)!=(e["shortfall"] is None):return False
        if r["shortfall"] is not None and not math.isclose(r["shortfall"],e["shortfall"],abs_tol=1e-9):return False
    return True

def summarize(c,commits,clock_commits,states,rows_at,lo,hi,is_browser,window_start,window_end,raw_out=None):
    ids=set();source=[];scheduled_receipt=[];delivery=[];render=[];end=[];frames=[];alert_latency=[];alert_render=[];alert_observations={};errors=0
    current=states[c["initialTick"]].copy()
    previous_tick=c["initialTick"]
    current_rows=rows_at[previous_tick].copy();row_errors=0;measured_bytes=0;rendered_ids=set();received_child_ids=set()
    events={e["revision"]:e for e in c["events"]}
    for e in c["events"]:
        expected=states[e["tick"]]
        expected_changes={(p,"Open") for p in expected-current}|{(p,"Cleared") for p in current-expected}
        actual={(a["id"],a["state"]) for a in e["alerts"]}
        errors+=int(actual!=expected_changes or len(actual)!=len(e["alerts"]))
        current=expected
        expected_rows=rows_at[e["tick"]]
        expected_changed={k:r for k,r in expected_rows.items() if r!=current_rows.get(k)}
        row_errors+=int(not compare_rows(e["rows"],expected_changed))
        current_rows=expected_rows
        if window_start<=e["at"]<window_end:
            measured_bytes+=e.get("wireBytes",0)
        if window_start<=e["readyAt"]<window_end:
            delivery.append(e["at"]-e["readyAt"])
        # Alert cohort: source onset in measured phase, including receipt during drain.
        for p,state in actual & expected_changes:
            wanted=state=="Open"
            onset=e["tick"]
            while onset>previous_tick+STEP and (p in states[onset-STEP])==wanted:
                onset-=STEP
            if lo<onset<=hi and onset in clock_commits:
                t=clock_commits[onset]
                alert_latency.append(e["at"]-t)
                alert_observations[(e["revision"],p,wanted)]=t
        previous_tick=e["tick"]
        for key in e["children"]:
            if key in commits and key not in ids:
                ids.add(key)
                source.append(e["readAt"]-commits[key][1])
                scheduled_receipt.append(e["at"]-commits[key][2])
    for r in c.get("renders",[]):
        e=events.get(r["revision"])
        if not e:continue
        if window_start<=e["readyAt"]<window_end:
            render.append(r["committed"]-e["at"])
        for visible in r.get("visible",[]):
            key=(r["revision"],visible["id"],visible["open"])
            if key in alert_observations:alert_render.append(r["committed"]-alert_observations[key])
        for key in e["children"]:
            if key in commits and key not in rendered_ids:
                rendered_ids.add(key)
                end.append(r["committed"]-commits[key][1])
    for fr in c.get("frames",[]):
        e=events.get(fr["revision"])
        if e and window_start<=e["readyAt"]<window_end:frames.append(fr["at"]-e["at"])
    received=sum(window_start<=e["readyAt"]<window_end for e in c["events"])
    if raw_out is not None:
        raw_out.append(dict(browser=is_browser,source_commit_to_mapped_ms=source,
            planned_write_to_receipt_ms=scheduled_receipt,delta_ready_to_received_ms=delivery,
            received_to_visible_dom_ms=render,source_commit_to_visible_dom_ms=end,
            received_to_next_frame_opportunity_ms=frames,observed_alert_transition_to_receipt_ms=alert_latency,
            observed_alert_transition_to_visible_row_ms=alert_render))
    return dict(browser=is_browser,missing=len(commits)-len(ids),gaps=c["gaps"],duplicates=c["duplicates"],
                error=c["error"],alert_transition_mismatch_batches=errors,intermediate_row_mismatch_batches=row_errors,
                received_payload_bytes_measured=measured_bytes,
                source_commit_to_mapped_ms=dist(source),planned_write_to_receipt_ms=dist(scheduled_receipt),delta_ready_to_received_ms=dist(delivery),
                received_to_visible_dom_ms=dist(render),source_commit_to_visible_dom_ms=dist(end),
                received_to_next_frame_opportunity_ms=dist(frames),
                observed_alert_transition_to_receipt_ms=dist(alert_latency),
                observed_alert_transition_to_visible_row_ms=dist(alert_render),
                measured_delta_count=received,rendered_delta_count=len(render),
                measured_children_correlated_to_render=len(rendered_ids),
                measured_children_render_correlation_pct=100*len(rendered_ids)/len(commits) if is_browser and commits else None)

async def trial(stack,fixture,fixture_hash,clients_n,browsers_n,poll,folder,pw,states,final,rows_at,live=None,export_raw=False):
    folder.mkdir(parents=True,exist_ok=False)
    dbfile=folder/"source.db";met=folder/"backend.json"
    stop_token=secrets.token_hex(32)
    env=dict(os.environ,SOURCE_DB=str(dbfile),METRICS_PATH=str(met),POLL_MS=str(poll),BENCHMARK_STOP_TOKEN=stop_token,BENCHMARK_PORT=str(PORT),
             TRANSPORT="signalr" if stack.endswith("signalr") else "ws", DOTNET_HOSTBUILDER__RELOADCONFIGONCHANGE="false")
    if stack=="python-ws":
        cmd=[sys.executable,str(HERE/"python/app.py")]
        cwd=HERE/"python"
    else:
        cmd=["dotnet",str(HERE/"dotnet/bin/Release/net10.0/Matched.dll"),"--urls",f"http://127.0.0.1:{PORT}"]
        cwd=HERE/"dotnet"
    light=[];pages=[];browser=None;proc=None;client_results=[];commits={};clock_commits={};rss=[];lags=[];browser_clocks=[];raw_client_samples=[];last_live=-1000;live_samples=[];live_event_index=0;live_cpu_previous=None;live_time_previous=None
    lo=fixture["warm"]*1000;hi=(fixture["warm"]+fixture["measure"])*1000
    clock_tasks=[];teardown_at=None;teardown_marker_ok=False;browser_version=None
    with closing(sqlite3.connect(dbfile)) as db,(folder/"backend.log").open("w") as log:
        db.execute("PRAGMA journal_mode=WAL");db.execute("PRAGMA synchronous=NORMAL")
        db.executescript(SCHEMA);write_batch(db,fixture["batches"][0])
        proc=subprocess.Popen(cmd,cwd=cwd,env=env,stdout=log,stderr=subprocess.STDOUT)
        try:
            await ready(proc)
            monitor=psutil.Process(proc.pid)
            idle_rss=monitor.memory_info().rss/2**20
            light=[Client(stack) for _ in range(clients_n-browsers_n)]
            await asyncio.gather(*(c.start() for c in light))
            if browsers_n:
                browser=await pw.chromium.launch(headless=True,executable_path=os.environ.get("MATCHED_CHROMIUM_EXECUTABLE") or None)
                browser_version=browser.version
                for i in range(browsers_n):
                    context=await browser.new_context(viewport={"width":1280,"height":900})
                    page=await context.new_page()
                    url=f"http://127.0.0.1:{UI}/?backend=http://127.0.0.1:{PORT}&transport="+env["TRANSPORT"]
                    await page.goto(url)
                    await page.wait_for_function("window.probe && (window.probe.ready || window.probe.error)",timeout=15000)
                    if await page.evaluate("window.probe.error"):raise RuntimeError(await page.evaluate("window.probe.error"))
                    pages.append(page)
                    browser_clocks.append(dict(before=await browser_clock_probe(page),during=[]))
            started=time.perf_counter();start_epoch=now();window_start=start_epoch+lo;window_end=start_epoch+hi;cpu0=cpu1=0
            c=monitor.cpu_times();cpu0=c.user+c.system;cpu_started=time.perf_counter()
            warmed_rss=monitor.memory_info().rss/2**20;rss.append(warmed_rss)
            for b in fixture["batches"][1:]:
                tick=b["tick"];deadline=started+tick/1000
                await asyncio.sleep(max(0,deadline-time.perf_counter()))
                before=now();write_batch(db,b);after=now();clock_commits[tick]=after
                if lo<tick<=hi:
                    lags.append(max(0,(time.perf_counter()-deadline)*1000))
                    commits.update((row[0],(before,after,start_epoch+tick)) for row in b["child"])
                    if tick%200==0:rss.append(monitor.memory_info().rss/2**20)
                if live is not None and (tick-last_live>=1000 or tick in (lo,hi,fixture["batches"][-1]["tick"])):
                    last_live=tick
                    # Observe one existing lightweight session without opening another connection.
                    representative=light[0] if light else None
                    recent=representative.events[live_event_index:] if representative else []
                    if representative:live_event_index=len(representative.events)
                    current_cpu=monitor.cpu_times()
                    cpu_seconds=current_cpu.user+current_cpu.system
                    sampled_time=time.perf_counter()
                    cpu_live=(100*(cpu_seconds-live_cpu_previous)/(sampled_time-live_time_previous)
                              if live_time_previous is not None and sampled_time>live_time_previous else None)
                    live_cpu_previous=cpu_seconds;live_time_previous=sampled_time
                    live_samples.append(dict(elapsed_s=tick/1000,committed=len(commits),
                        rss_mib=round(monitor.memory_info().rss/2**20,2),
                        cpu_pct_one_core=round(cpu_live,2) if cpu_live is not None else None,
                        representative_t3_p95_ms=dist([e["at"]-e["readyAt"] for e in recent])["p95"],
                        representative_delta_count=len(recent),
                        lightweight_connected=sum(not c.error for c in light),
                        writer_lag_ms=round(max(0,(time.perf_counter()-deadline)*1000),3)))
                    live.update(phase="warm-up" if tick<=lo else "measurement" if tick<=hi else "recovery",
                                samples=live_samples)
                    atomic_json(folder.parents[1]/"live.json",live)
                if tick==lo:
                    c=monitor.cpu_times();cpu0=c.user+c.system;cpu_started=time.perf_counter()
                    warmed_rss=monitor.memory_info().rss/2**20;rss.append(warmed_rss)
                if lo<tick<=hi and (tick==lo+STEP or (tick-lo)%5000==0) and not any(not t.done() for t in clock_tasks):
                    clock_tasks.append(asyncio.create_task(sample_during(pages,browser_clocks,tick)))
                if tick==hi:
                    c=monitor.cpu_times();cpu1=c.user+c.system;cpu_elapsed=time.perf_counter()-cpu_started
            replay_end=now()
            await asyncio.gather(*clock_tasks)
            if live is not None:
                live["phase"]="drain and validation";atomic_json(folder.parents[1]/"live.json",live)
            last=fixture["batches"][-1]["tick"]
            for _ in range(50):
                snap=await asyncio.to_thread(snapshot_http)
                if snap["tick"]==last:break
                await asyncio.sleep(.1)
            else:raise RuntimeError("final clock not applied")
            await asyncio.sleep(1)
            correct_final=compare_rows(snap["rows"],final)
            for c in light:client_results.append(summarize(c.result(),commits,clock_commits,states,rows_at,lo,hi,False,window_start,window_end,raw_client_samples if export_raw else None))
            for index,page in enumerate(pages):
                browser_clocks[index]["after"]=await browser_clock_probe(page)
                c=await page.evaluate("window.probe")
                browser_result=summarize(c,commits,clock_commits,states,rows_at,lo,hi,True,window_start,window_end,raw_client_samples if export_raw else None)
                browser_result["last_grid_mismatch"]=c.get("lastGridMismatch")
                browser_result["signalr_wire_hook_count"]=c.get("signalrWireHookCount",0)
                client_results.append(browser_result)
        finally:
            for t in clock_tasks:
                if not t.done():t.cancel()
            await asyncio.gather(*clock_tasks,return_exceptions=True)
            # Set a server-side teardown marker BEFORE deliberately closing clients.
            teardown_at=now()
            if proc.poll() is None:
                try:
                    req=Request(f"http://127.0.0.1:{PORT}/_benchmark/teardown",data=b"",method="POST",headers={"X-Benchmark-Token":stop_token})
                    with urlopen(req,timeout=3):teardown_marker_ok=True
                except OSError:pass
            for c in light:
                with suppress(Exception):await c.stop()
            if browser:await browser.close()
            if proc.poll() is None:
                # HTTP graceful stop also works on Windows, where SIGTERM is not graceful.
                try:
                    req=Request(f"http://127.0.0.1:{PORT}/_benchmark/stop",method="POST",
                                headers={"X-Benchmark-Token":stop_token})
                    with urlopen(req,timeout=3):pass
                except OSError:
                    if os.name!="nt" and proc.poll() is None:proc.send_signal(signal.SIGTERM)
                try:proc.wait(timeout=15)
                except subprocess.TimeoutExpired:proc.kill();proc.wait()
            if not met.exists():raise RuntimeError("Backend did not export metrics; inspect backend.log")
    if live is not None:atomic_json(folder/"live-samples.json",live_samples)
    if export_raw:
        with gzip.open(folder/"client-samples.json.gz","wt",encoding="utf-8") as stream:
            json.dump(raw_client_samples,stream,separators=(",",":"))
    raw=json.loads(met.read_text())
    failure_events=classify_failure_phases(raw["failure_events"],start_epoch,window_start,window_end,replay_end,teardown_at)
    unexpected=sum(not e["expected"] for e in failure_events)
    clock=clock_quality(browser_clocks)
    samples=[x for x in raw["samples"] if window_start<=x["startedAt"]<window_end]
    incremental=[x for x in samples if not x["full"]]
    full=[x for x in samples if x["full"]]
    expected_count=RATES[fixture["profile"]]*fixture["measure"]//60
    correct=(correct_final and len(commits)==expected_count and len(client_results)==clients_n and teardown_marker_ok and raw["failures"]==unexpected==0 and
             all(not c["missing"] and not c["gaps"] and not c["error"] and not c["alert_transition_mismatch_batches"] and not c["intermediate_row_mismatch_batches"] for c in client_results)
             and bool(samples) and all(c["rendered_delta_count"]>0 for c in client_results if c["browser"]))
    result=dict(stack=stack,profile=fixture["profile"],seed=fixture["seed"],fixture_sha256=fixture_hash,
                sessions=clients_n,browsers=browsers_n,measured_seconds=fixture["measure"],
                browser_version=browser_version,browser_source="custom" if os.environ.get("MATCHED_CHROMIUM_EXECUTABLE") else "playwright",
                offered_per_minute=RATES[fixture["profile"]],committed=len(commits),
                actual_per_minute=len(commits)*60/fixture["measure"],poll_ms=poll,
                final_targets=len(final),correct=correct,final_state_correct=correct_final,
                source_query_mapping_ms=dist([s["query"] for s in samples]),
                incremental_query_ms=dist([s["query"] for s in incremental]),full_query_ms=dist([s["query"] for s in full]),
                facts_per_batch=dist([s["parents"]+s["schedules"]+s["children"] for s in samples]),
                children_per_batch=dist([s["children"] for s in samples]),changed_rows_per_batch=dist([s["changedRows"] for s in samples]),
                measured_poll_count=len(samples),full_poll_count=len(full),
                measurement_start_epoch_ms=window_start,measurement_end_epoch_ms=window_end,
                browser_clock_offset_probes=browser_clocks,
                clock_quality=clock,
                clock_note="Cross-process epoch timings are unadjusted; probe consistency is diagnostic only. Invalid or missing bounds preclude cross-clock ranking.",
                cache_rules_projection_ms=dist([s["apply"] for s in samples]),
                peak_sampled_rss_mib=round(max(rss),2),startup_preclient_rss_mib=round(idle_rss,2),warmup_end_rss_mib=round(warmed_rss,2),
                cpu_percent_one_core=round(100*(cpu1-cpu0)/cpu_elapsed,2),cpu_sample_elapsed_seconds=cpu_elapsed,
                max_sampled_queue=max((s["depth"] for s in samples),default=None),
                writer_lag_ms=dist(lags),backend_failures=unexpected,backend_failure_events=failure_events,
                expected_teardown_disconnects=sum(e["expected"] for e in failure_events),teardown_marker_ok=teardown_marker_ok,client_results=client_results,
                raw_client_samples_exported=export_raw)
    (folder/"report.json").write_text(json.dumps(result,indent=2))
    def worst(key,p="p95"):
        return max((c[key][p] for c in client_results if c[key][p] is not None),default=None)
    compact={k:v for k,v in result.items() if k!="client_results"}
    compact.update(worst_t1_p95=worst("source_commit_to_mapped_ms"),worst_t3_p95=worst("delta_ready_to_received_ms"),
                   worst_t4_p95=worst("received_to_visible_dom_ms"),worst_e2e_p95=worst("source_commit_to_visible_dom_ms"),
                   worst_alert_receipt_p95=worst("observed_alert_transition_to_receipt_ms"),
                   worst_alert_visible_p95=worst("observed_alert_transition_to_visible_row_ms"),
                   missing=sum(c["missing"] for c in client_results),alert_mismatches=sum(c["alert_transition_mismatch_batches"] for c in client_results),
                   intermediate_row_mismatches=sum(c["intermediate_row_mismatch_batches"] for c in client_results))
    metric_keys={"t1":"source_commit_to_mapped_ms","t3":"delta_ready_to_received_ms",
                 "t4":"received_to_visible_dom_ms","e2e":"source_commit_to_visible_dom_ms",
                 "alert":"observed_alert_transition_to_receipt_ms","alert_visible":"observed_alert_transition_to_visible_row_ms",
                 "planned_receipt":"planned_write_to_receipt_ms"}
    compact["worst_client_metrics"]={k:{p:worst(v,p) for p in ("p50","p95","p99","max")} for k,v in metric_keys.items()}
    compact["median_lightweight_payload_bytes"]=statistics.median([c["received_payload_bytes_measured"] for c in client_results if not c["browser"]]) if any(not c["browser"] for c in client_results) else None
    compact["min_browser_render_correlation_pct"]=min((c["measured_children_render_correlation_pct"] for c in client_results if c["browser"]),default=None)
    compact["total_revision_gaps"]=sum(c["gaps"] for c in client_results)
    compact["browser_diagnostics"]=[dict(error=c["error"],last_grid_mismatch=c.get("last_grid_mismatch"),rendered_delta_count=c["rendered_delta_count"],signalr_wire_hook_count=c.get("signalr_wire_hook_count")) for c in client_results if c["browser"]]
    compact["max_browser_clock_probe_round_trip_ms"]=clock["max_round_trip_ms"]
    compact["worst_lightweight_t3"]={p:max((c["delta_ready_to_received_ms"][p] for c in client_results if not c["browser"] and c["delta_ready_to_received_ms"][p] is not None),default=None) for p in ("p50","p95","p99","max")}
    print("TRIAL "+json.dumps(compact,separators=(",",":")),flush=True)
    return compact

class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self,*args):pass

async def main(args):
    out=Path(args.output).resolve();out.mkdir(parents=True,exist_ok=False)
    server=http.server.ThreadingHTTPServer(("127.0.0.1",UI),functools.partial(Quiet,directory=str(HERE/"ui-dist")))
    threading.Thread(target=server.serve_forever,daemon=True).start()
    summary=dict(method="matched three-stack replay",ui_revision="ag-grid-32.3.3-async25",measurement_revision="phase-clock-v3",commit=os.environ.get("BENCHMARK_SOURCE_REVISION") or subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip(),python=sys.version,dotnet=subprocess.check_output(["dotnet","--version"],text=True).strip(),
                 platform=sys.platform,logical_cpus=os.cpu_count(),total_trials=len(args.profiles)*len(args.sessions)*args.repetitions*len(STACKS),results=[])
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
                            args.recovery if profile=="burst" else 0,args.exception_rate)
                        content=json.dumps(fixture,sort_keys=True,separators=(",",":")).encode()
                        fingerprint=hashlib.sha256(content).hexdigest()
                        case=out/f"{profile}-{sessions}-r{rep+1}";case.mkdir()
                        (case/"fixture.json").write_bytes(content)
                        states,final,rows_at=oracle(fixture)
                        order=STACKS[rep%3:]+STACKS[:rep%3]
                        for stack in order:
                            live.update(phase="connecting",stack=stack,profile=profile,seed=seed,sessions=sessions,samples=[])
                            atomic_json(out/"live.json",live)
                            try:
                                result=await trial(stack,fixture,fingerprint,sessions,args.browsers,args.poll_ms,case/stack,pw,states,final,rows_at,live if args.monitor else None,args.raw_samples)
                            except BaseException as exc:
                                result=dict(stack=stack,profile=profile,seed=seed,fixture_sha256=fingerprint,
                                    sessions=sessions,browsers=args.browsers,poll_ms=args.poll_ms,
                                    measured_seconds=args.seconds,offered_per_minute=RATES[profile],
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

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--profiles",nargs="+",choices=list(RATES),default=list(RATES))
    p.add_argument("--sessions",nargs="+",type=int,default=[20,30])
    p.add_argument("--repetitions",type=int,default=3)
    p.add_argument("--seed",type=int,default=42)
    p.add_argument("--warmup",type=int,default=20)
    p.add_argument("--seconds",type=int,default=60)
    p.add_argument("--recovery",type=int,default=60)
    p.add_argument("--poll-ms",type=int,choices=[50,100],default=100)
    p.add_argument("--browsers",type=int,default=1)
    p.add_argument("--exception-rate",type=float,default=.1)
    p.add_argument("--monitor",action="store_true",help="sample live progress/RSS once per second")
    p.add_argument("--raw-samples",action="store_true",help="export gzip JSON client latency samples after each trial")
    p.add_argument("--parity-report",help="optional parity-report.json to embed in report")
    p.add_argument("--output",default=str(ROOT/"benchmark-results"/("matched-"+time.strftime("%Y%m%d-%H%M%S"))))
    args=p.parse_args()
    if min(args.sessions)<=0 or min(args.repetitions,args.seconds)<=0 or args.warmup<0 or args.recovery<0 or args.browsers<1 or not 0<=args.exception_rate<=1:p.error("invalid test parameters")
    if any(RATES[x]*args.seconds%60 for x in args.profiles):p.error("duration must yield an integer offered child count")
    asyncio.run(main(args))
