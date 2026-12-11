"""Execute one stack against one fixture. Preserve the measured boundaries and failure gates."""
import asyncio
import gzip
import json
import os
import signal
import sqlite3
import statistics
import subprocess
import time
from contextlib import closing, suppress
from urllib.request import Request, urlopen
import psutil
from report import atomic_json
from .constants import PORT, UI, RATES, STEP, MARKET_OPEN
from .backend import backend_command, ready, snapshot_http
from .database import initialize_database, write_batch
from .clients import Client
from .clock import now, browser_clock_probe, sample_during, clock_quality, BrowserCalibration, host_clock_sample, host_clock_quality
from .failures import classify_failure_phases
from .validation import compare_rows
from .metrics import dist, summarize, market_summary
from .workload import measured_count

# Own one trial's database, processes, clients, replay, cleanup and report; never share mutable trial state.
async def trial(stack,fixture,fixture_hash,clients_n,browsers_n,poll,folder,pw,states,final,rows_at,live=None,export_raw=False):
    folder.mkdir(parents=True,exist_ok=False)
    dbfile=folder/"source.db";met=folder/"backend.json"
    cmd, cwd, env, stop_token = backend_command(stack, dbfile, met, poll)
    print(f"Starting {stack}; SQLite source: {dbfile}", flush=True)
    light=[];pages=[];browser=None;proc=None;client_results=[];commits={};clock_commits={};rss=[];lags=[];browser_clocks=[];raw_client_samples=[];last_live=-1000;live_samples=[];live_event_index=0;live_cpu_previous=None;live_time_previous=None
    market=fixture["profile"]==MARKET_OPEN
    opening_ids=set(fixture["opening_ids"]) if market else None
    resource_samples=[]
    resource_cpu=resource_time=None
    lo=fixture["warm"]*1000;hi=(fixture["warm"]+fixture["measure"])*1000
    host_samples=[]
    clock_tasks=[];teardown_at=None;teardown_marker_ok=False;browser_version=None
    with closing(sqlite3.connect(dbfile)) as db,(folder/"backend.log").open("w") as log:
        initialize_database(db, fixture)
        proc=subprocess.Popen(cmd,cwd=cwd,env=env,stdout=log,stderr=subprocess.STDOUT)
        try:
            # Phase 1: connect all clients before the measured replay starts.
            await ready(proc)
            monitor=psutil.Process(proc.pid)
            idle_rss=monitor.memory_info().rss/2**20
            shared_evidence={} if market else None
            light=[Client(stack,shared_evidence) for _ in range(clients_n-browsers_n)]
            await asyncio.gather(*(c.start() for c in light))
            if browsers_n:
                browser=await pw.chromium.launch(headless=True,executable_path=os.environ.get("MATCHED_CHROMIUM_EXECUTABLE") or None)
                browser_version=browser.version
                for i in range(browsers_n):
                    context=await browser.new_context(viewport={"width":1280,"height":900})
                    page=await context.new_page()
                    url=f"http://127.0.0.1:{UI}/?backend=http://127.0.0.1:{PORT}&transport="+env["TRANSPORT"]
                    await page.goto(url)
                    await page.wait_for_function("window.probe && (window.probe.ready || window.probe.error)",timeout=15000,polling=100)
                    if await page.evaluate("window.probe.error"):raise RuntimeError(await page.evaluate("window.probe.error"))
                    pages.append(page)
                    browser_clocks.append(dict(before=await browser_clock_probe(page),during=[]))
            # Phase 2: pace writes using monotonic deadlines; retain epoch timestamps for correlation.
            host_samples.append(host_clock_sample())
            started=time.perf_counter();start_epoch=now();window_start=start_epoch+lo;window_end=start_epoch+hi;cpu0=cpu1=0
            c=monitor.cpu_times();cpu0=c.user+c.system;cpu_started=time.perf_counter()
            warmed_rss=monitor.memory_info().rss/2**20;rss.append(warmed_rss)
            for b in fixture["batches"][1:]:
                tick=b["tick"];deadline=started+tick/1000
                await asyncio.sleep(max(0,deadline-time.perf_counter()))
                before=now();write_batch(db,b);after=now();clock_commits[tick]=after
                host_samples.append(host_clock_sample())
                if lo<tick<=hi:
                    lags.append(max(0,(time.perf_counter()-deadline)*1000))
                    commits.update((row[0],(before,after,start_epoch+tick)) for row in b["child"])
                    if tick%200==0:rss.append(monitor.memory_info().rss/2**20)
                if market and lo<=tick<=hi and (tick-lo)%1000==0:
                    current_cpu=monitor.cpu_times()
                    cpu_seconds=current_cpu.user+current_cpu.system
                    sampled_time=time.perf_counter()
                    cpu_pct=(100*(cpu_seconds-resource_cpu)/(sampled_time-resource_time)
                             if resource_time is not None and sampled_time>resource_time else None)
                    resource_cpu=cpu_seconds;resource_time=sampled_time
                    resource_samples.append(dict(elapsed_s=(tick-lo)/1000,
                        rss_mib=round(monitor.memory_info().rss/2**20,2),
                        cpu_pct_one_core=cpu_pct,committed=len(commits),
                        writer_lag_ms=round(max(0,(time.perf_counter()-deadline)*1000),3)))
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
                if tick<=hi and (tick==STEP or tick==lo+STEP or tick%5000==0) and not any(not t.done() for t in clock_tasks):
                    clock_tasks.append(asyncio.create_task(sample_during(pages,browser_clocks,tick)))
                if tick==hi:
                    c=monitor.cpu_times();cpu1=c.user+c.system;cpu_elapsed=time.perf_counter()-cpu_started
            # Phase 3: drain pending revisions and verify each client before teardown.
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
            # End probes must bracket the measured/drained events, not the potentially long offline validation.
            await sample_during(pages,browser_clocks,last)
            browser_results=await asyncio.gather(*(page.evaluate("window.probe") for page in pages))
            after_probes=await asyncio.gather(*(browser_clock_probe(page) for page in pages))
            host_samples.append(host_clock_sample())
            for index,probe in enumerate(after_probes):browser_clocks[index]["after"]=probe
            for c in light:client_results.append(summarize(c.result(),commits,clock_commits,states,rows_at,lo,hi,False,window_start,window_end,raw_client_samples if export_raw else None,opening_ids))
            for index,c in enumerate(browser_results):
                calibration=BrowserCalibration(browser_clocks[index])
                browser_result=summarize(c,commits,clock_commits,states,rows_at,lo,hi,True,window_start,window_end,raw_client_samples if export_raw else None,opening_ids,calibration)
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
    # Phase 4: derive report metrics after timed replay and transport teardown.
    raw=json.loads(met.read_text())
    failure_events=classify_failure_phases(raw["failure_events"],start_epoch,window_start,window_end,replay_end,teardown_at)
    unexpected=sum(not e["expected"] for e in failure_events)
    clock=clock_quality(browser_clocks,host_clock_quality(host_samples))
    if clock['status']=='calibrated' and any(c.get('uncalibrated_browser_events',0) for c in client_results):clock['status']='insufficient_coverage'
    samples=[x for x in raw["samples"] if window_start<=x["startedAt"]<window_end]
    incremental=[x for x in samples if not x["full"]]
    full=[x for x in samples if x["full"]]
    expected_count=measured_count(fixture)
    correct=(correct_final and len(commits)==expected_count and len(client_results)==clients_n and teardown_marker_ok and raw["failures"]==unexpected==0 and
             all(not c["missing"] and not c["gaps"] and not c["error"] and not c["alert_transition_mismatch_batches"] and not c["intermediate_row_mismatch_batches"] for c in client_results)
             and bool(samples) and all(c["rendered_delta_count"]>0 for c in client_results if c["browser"]))
    result=dict(stack=stack,profile=fixture["profile"],seed=fixture["seed"],fixture_sha256=fixture_hash,
                sessions=clients_n,browsers=browsers_n,measured_seconds=fixture["measure"],
                browser_version=browser_version,browser_source="custom" if os.environ.get("MATCHED_CHROMIUM_EXECUTABLE") else "playwright",
                offered_per_minute=expected_count*60/fixture["measure"],expected_count=expected_count,committed=len(commits),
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
                clock_note="Browser cross-clock timestamps use time-local interpolated calibration; same-clock durations unchanged. Host steps or inadequate browser coverage preclude affected comparisons. Signed residuals retained; uncertainty is diagnostic.",
                cache_rules_projection_ms=dist([s["apply"] for s in samples]),
                peak_sampled_rss_mib=round(max(rss),2),startup_preclient_rss_mib=round(idle_rss,2),warmup_end_rss_mib=round(warmed_rss,2),
                cpu_percent_one_core=round(100*(cpu1-cpu0)/cpu_elapsed,2),cpu_sample_elapsed_seconds=cpu_elapsed,
                max_sampled_queue=max((s["depth"] for s in samples),default=None),
                writer_lag_ms=dist(lags),backend_failures=unexpected,backend_failure_events=failure_events,
                expected_teardown_disconnects=sum(e["expected"] for e in failure_events),teardown_marker_ok=teardown_marker_ok,client_results=client_results,
                raw_client_samples_exported=export_raw)
    if market:
        result["market_open"]=market_summary(fixture,client_results,samples,resource_samples,commits,window_start)
    (folder/"report.json").write_text(json.dumps(result,indent=2))
    # Return the worst available client percentile; preserve missing measurements as None.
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
    compact["host_clock_samples_count"]=len(host_samples)
    compact["max_browser_clock_probe_round_trip_ms"]=clock["max_round_trip_ms"]
    compact["worst_lightweight_t3"]={p:max((c["delta_ready_to_received_ms"][p] for c in client_results if not c["browser"] and c["delta_ready_to_received_ms"][p] is not None),default=None) for p in ("p50","p95","p99","max")}
    print("TRIAL "+json.dumps({k:v for k,v in compact.items() if k!="market_open"},separators=(",",":")),flush=True)
    return compact
