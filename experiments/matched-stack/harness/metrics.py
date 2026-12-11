"""Latency cohorts and correctness evidence for each client; all latency units are milliseconds."""
import math
from collections import defaultdict
from .constants import STEP
from .validation import compare_rows

# Calculate nearest-rank percentiles and keep negative cross-clock observations.
def dist(values):
    s=sorted(values)
    if not s:return dict(n=0,p50=None,p95=None,p99=None,max=None,negative=0)
    return dict(n=len(s),p50=round(s[math.ceil(.5*len(s))-1],3),
                p95=round(s[math.ceil(.95*len(s))-1],3),p99=round(s[math.ceil(.99*len(s))-1],3),
                max=round(s[-1],3),negative=sum(x<0 for x in s))

# Validate observed deltas against the oracle and correlate commits, receives and visible renders.
def summarize(c,commits,clock_commits,states,rows_at,lo,hi,is_browser,window_start,window_end,raw_out=None, opening_ids=None, calibration=None):
    ids=set();source=[];scheduled_receipt=[];delivery=[];render=[];end=[];frames=[];alert_latency=[];alert_render=[];alert_observations={};errors=0
    current=states[c["initialTick"]].copy()
    previous_tick=c["initialTick"]
    sparse=hasattr(rows_at,"changed_between")
    current_rows=None if sparse else rows_at[previous_tick].copy()
    row_errors=0;measured_bytes=0;rendered_ids=set()
    market=opening_ids is not None
    bins=defaultdict(lambda: defaultdict(list))
    uncalibrated=0
    def host_time(value):
        nonlocal uncalibrated
        if not is_browser or calibration is None:return value
        corrected=calibration.to_host(value)
        if corrected is None:uncalibrated+=1
        return corrected
    opening_seen=set();opening_mapped=[];opening_received=[];opening_source=[]
    def add(key, elapsed_ms, value):
        if market and 0 <= elapsed_ms < hi-lo:
            bins[int(elapsed_ms)//60000][key].append(value)
    events={e["revision"]:e for e in c["events"]}
    for e in c["events"]:
        expected=states[e["tick"]]
        expected_changes={(p,"Open") for p in expected-current}|{(p,"Cleared") for p in current-expected}
        actual={(a["id"],a["state"]) for a in e["alerts"]}
        errors+=int(actual!=expected_changes or len(actual)!=len(e["alerts"]))
        current=expected
        if sparse:
            expected_changed=rows_at.changed_between(previous_tick,e["tick"])
        else:
            expected_rows=rows_at[e["tick"]]
            expected_changed={k:r for k,r in expected_rows.items() if r!=current_rows.get(k)}
            current_rows=expected_rows
        row_errors+=int(not compare_rows(e["rows"],expected_changed))
        relevant=window_start<=e["readyAt"]<window_end or lo<e["tick"]<=hi and (e["children"] or e["alerts"])
        received_at=host_time(e["at"]) if relevant else (calibration.to_host(e["at"]) if is_browser and calibration is not None else e["at"])
        if received_at is not None and window_start<=received_at<window_end:
            measured_bytes+=e.get("wireBytes",0)
        if received_at is not None and window_start<=e["readyAt"]<window_end:
            delivery.append(received_at-e["readyAt"])
            add("t3",e["readyAt"]-window_start,delivery[-1])
        # Alert cohort: source onset in measured phase, including receipt during drain.
        for p,state in actual & expected_changes:
            wanted=state=="Open"
            onset=e["tick"]
            while onset>previous_tick+STEP and (p in states[onset-STEP])==wanted:
                onset-=STEP
            if received_at is not None and lo<onset<=hi and onset in clock_commits:
                t=clock_commits[onset]
                alert_latency.append(received_at-t)
                add("alert",onset-lo-1,alert_latency[-1])
                alert_observations[(e["revision"],p,wanted)]=t
        previous_tick=e["tick"]
        for key in e["children"]:
            if key in commits and key not in ids:
                ids.add(key)
                source.append(e["readAt"]-commits[key][1])
                if received_at is not None:scheduled_receipt.append(received_at-commits[key][2])
                add("t1",commits[key][2]-window_start-1,source[-1])
                if market and key in opening_ids:
                    opening_seen.add(key)
                    opening_mapped.append(e["readAt"]-window_start)
                    if received_at is not None:opening_received.append(received_at-window_start)
                    opening_source.append(source[-1])
    for r in c.get("renders",[]):
        e=events.get(r["revision"])
        if not e:continue
        if window_start<=e["readyAt"]<window_end:
            render.append(r["committed"]-e["at"])
            add("t4",e["readyAt"]-window_start,render[-1])
        relevant=window_start<=e["readyAt"]<window_end or lo<e["tick"]<=hi and (e["children"] or e["alerts"])
        committed_at=host_time(r["committed"]) if relevant else None
        for visible in r.get("visible",[]):
            key=(r["revision"],visible["id"],visible["open"])
            if committed_at is not None and key in alert_observations:alert_render.append(committed_at-alert_observations[key])
        for key in e["children"]:
            if key in commits and key not in rendered_ids:
                rendered_ids.add(key)
                if committed_at is not None:
                    end.append(committed_at-commits[key][1])
                    add("e2e",commits[key][2]-window_start-1,end[-1])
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
    result=dict(browser=is_browser,missing=len(commits)-len(ids),gaps=c["gaps"],duplicates=c["duplicates"],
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
    result["uncalibrated_browser_events"]=uncalibrated
    if market:
        result["minute_metrics"]={minute:{key:dist(values) for key,values in metrics.items()}
                                  for minute,metrics in bins.items()}
        result["opening"]=dict(seen=len(opening_seen),
            mapped_complete_ms=max(opening_mapped) if len(opening_seen)==len(opening_ids) else None,
            received_complete_ms=max(opening_received) if len(opening_received)==len(opening_ids) else None,
            source_latency_ms=dist(opening_source))
    return result


def market_summary(fixture, clients, samples, resource_samples, commits, window_start):
    """Summarise the opening cohort and minute cohorts without pooling client percentiles."""
    opening_ids=set(fixture["opening_ids"])
    opening_commits=[commits[k][1]-window_start for k in opening_ids if k in commits]
    def complete(key):
        values=[c["opening"][key] for c in clients]
        return max(values) if values and all(v is not None for v in values) else None
    # Keep opening completion distinct from per-child latency.
    opening=dict(offered=len(opening_ids), committed=len(opening_commits),
                 committed_complete_ms=max(opening_commits) if len(opening_commits)==len(opening_ids) else None,
                 mapped_complete_ms=complete("mapped_complete_ms"),
                 all_clients_received_ms=complete("received_complete_ms"),
                 min_client_received=min((c["opening"]["seen"] for c in clients),default=0),
                 worst_t1_p95=max((c["opening"]["source_latency_ms"]["p95"] for c in clients
                                   if c["opening"]["source_latency_ms"]["p95"] is not None),default=None))
    duration=fixture["measure"]
    lo=fixture["warm"]*1000
    minutes=[]
    for minute in range((duration+59)//60):
        start=minute*60;end=min(duration,start+60)
        polls=[s for s in samples if start*1000 <= s["startedAt"]-window_start < end*1000]
        resources=[s for s in resource_samples if start < s["elapsed_s"] <= end]
        offered=sum(len(b["child"]) for b in fixture["batches"] if lo+start*1000 < b["tick"] <= lo+end*1000)
        row=dict(elapsed_s=end,offered=offered,offered_per_minute=offered*60/(end-start),
                 committed=sum(start*1000 < v[1]-window_start <= end*1000 for v in commits.values()),
                 t2_p95=dist([s["apply"] for s in polls])["p95"],
                 query_p95=dist([s["query"] for s in polls])["p95"],
                 queue_max=max((s["depth"] for s in polls),default=None),
                 rss_peak_mib=max((s["rss_mib"] for s in resources),default=None))
        cpu=[s["cpu_pct_one_core"] for s in resources if s["cpu_pct_one_core"] is not None]
        row["cpu_mean_pct"]=sum(cpu)/len(cpu) if cpu else None
        for key in ("t1","t3","t4","e2e","alert"):
            values=[c["minute_metrics"].get(minute,{}).get(key,{}).get("p95") for c in clients]
            row[key+"_p95"]=max((v for v in values if v is not None),default=None)
        minutes.append(row)
    return dict(opening=opening,minutes=minutes,rate_profile=fixture["rate_profile"],
                opening_burst_ms=fixture["opening_burst_ms"],resource_samples=resource_samples)
