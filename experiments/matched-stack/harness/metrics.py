"""Latency cohorts and correctness evidence for each client; all latency units are milliseconds."""
import math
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
