"""Retain diagnostic evidence, including incomplete trials."""
import json
from report import atomic_json

# Tag each recorded failure with its benchmark phase, including intentional teardown.
def classify_failure_phases(events,start,window_start,window_end,replay_end,teardown_at):
    for event in events:
        at=event["epoch_ms"]
        event["phase"]=("teardown" if event["teardown"] or (teardown_at is not None and at>=teardown_at)
            else "startup" if at<start else "warmup" if at<window_start else "measurement" if at<window_end
            else "recovery" if at<replay_end else "drain")
    return events

# Persist a failed trial even if startup failed before creating the trial folder.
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
