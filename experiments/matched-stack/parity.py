"""Exact same observed batch boundaries, independent per-batch oracle and compute-only pilot.

No SQLite/transport/browser in this check. Candidate timers wrap Apply only.
Run after Release build. The real-time harness is a distinct experiment.
"""
import argparse,json,math,random,subprocess,sys,time
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE/"python"))
from engine import Engine
from run import make_fixture,dist

# Construct deterministic corrections, duplicate identities, orphans and future observations.
def edge_fixture():
    # Duplicate, orphan, future timestamp, correction back and forth, late observation.
    return {"batches":[
        {"tick":0,"parent":[],"schedule":[["s","p",300,600]],"child":[["c","p",200,300]]},
        {"tick":100,"parent":[["p",1000]],"schedule":[["s","p",300,600]],"child":[["c","p",200,300]]},
        {"tick":150,"parent":[],"schedule":[["s","p",400,500]],"child":[["c","p",250,200]]},
        {"tick":200,"parent":[],"schedule":[["s","p",300,600]],"child":[["c","p",200,300]]},
        {"tick":300,"parent":[],"schedule":[],"child":[]},
        {"tick":400,"parent":[],"schedule":[],"child":[["c","p",200,550]]},
        {"tick":500,"parent":[["p",1200]],"schedule":[["s","p",600,700]],"child":[["d","p",400,100]]},
        {"tick":600,"parent":[],"schedule":[],"child":[]},
        {"tick":700,"parent":[],"schedule":[],"child":[["d","p",400,200]]},
    ]}

# Compute every result independently by scanning facts, not candidate heaps.
def reference(batches):
    parents={};schedule={};children={};previous={};opened=set();revision=0
    for b in batches:
        tick=b["tick"];revision+=1
        seen=sorted({r[0] for r in b["child"] if r[0] not in children})
        parents.update(b["parent"])
        for r in b["schedule"]:schedule[r[0]]=r[1:]
        for r in b["child"]:children[r[0]]=r[1:]
        rows={}
        for key,qty in parents.items():
            ss=[r for r in schedule.values() if r[0]==key]
            cc=[r for r in children.values() if r[0]==key]
            expected=sum(r[2] for r in ss if r[1]<=tick)
            generated=sum(r[2] for r in cc if r[1]<=tick)
            shortfall=100.0*(expected-generated)/qty if expected else None
            rows[key]=dict(id=key,qty=qty,expected=expected,generated=generated,childCount=len(cc),
                           shortfall=shortfall,open=shortfall is not None and shortfall>=10)
        now={k for k,r in rows.items() if r["open"]}
        alerts=[dict(id=k,state="Open" if k in now else "Cleared",tick=tick) for k in sorted(now^opened)]
        changed=[rows[k] for k in sorted(rows) if rows[k]!=previous.get(k)]
        yield dict(tick=tick,delta=dict(tick=tick,revision=revision,rows=changed,alerts=alerts,children=seen),
                   snapshot=dict(tick=tick,revision=revision,rows=list(rows.values())))
        previous=rows;opened=now

# Remove transport timestamps and sort snapshots for semantic comparison.
def canonical(event):
    d=event["delta"];d.pop("readAt",None);d.pop("readyAt",None)
    event["snapshot"]["rows"].sort(key=lambda r:r["id"])
    return event

# Recursively compare the entire output with an explicit numeric tolerance.
def check(a,b,path=""):
    if isinstance(a,float) or isinstance(b,float):
        if not isinstance(a,(float,int)) or not isinstance(b,(float,int)) or not math.isclose(a,b,rel_tol=1e-12,abs_tol=1e-10):
            raise AssertionError(f"{path}: {a} != {b}")
    elif isinstance(a,dict) and isinstance(b,dict):
        assert a.keys()==b.keys(),path
        for k in a:check(a[k],b[k],path+"/"+k)
    elif isinstance(a,list) and isinstance(b,list):
        assert len(a)==len(b),path
        for i,(x,y) in enumerate(zip(a,b)):check(x,y,path+"/"+str(i))
    else:assert a==b,f"{path}: {a} != {b}"

# Replay identical pre-mapped batches in both engines; time only Apply after warm-up.
def run_case(name,fixture,output):
    path=output/(name+".json");path.write_text(json.dumps(fixture,separators=(",",":")))
    batches=fixture["batches"]
    # Pre-map input outside measured section.
    mapped=[(b["tick"],[list(map(tuple,b[k])) for k in ("parent","schedule","child")]) for b in batches]
    for repeat in range(4):
        engine=Engine();events=[];samples=[]
        for tick,facts in mapped:
            start=time.perf_counter_ns();delta=engine.apply(tick,facts);ms=(time.perf_counter_ns()-start)/1e6
            if repeat==3:
                samples.append(ms)
                # Serialize now, before later state changes.
                events.append(json.loads(json.dumps(dict(tick=tick,delta=delta,snapshot=engine.snapshot))))
    dll=HERE/"dotnet/bin/Release/net10.0/Matched.dll"
    result=subprocess.run(["dotnet",str(dll),"--parity",str(path)],check=True,capture_output=True,text=True)
    cs=[json.loads(line) for line in result.stdout.splitlines() if line.strip()]
    cs_samples=cs.pop()["samples"]
    gold=list(reference(batches))
    assert len(events)==len(cs)==len(gold)
    for index,(p,c,g) in enumerate(zip(events,cs,gold)):
        check(canonical(p),canonical(g),f"{name}/python/{index}")
        check(canonical(c),canonical(g),f"{name}/dotnet/{index}")
    report=dict(case=name,batches=len(batches),all_intermediate_snapshots_and_deltas_match=True,
                python_apply_ms=dist(samples),dotnet_apply_ms=dist(cs_samples),
                note="Fourth identical replay after three warmup passes; timings from one run, not decision-grade.")
    print("PARITY "+json.dumps(report),flush=True);return report

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--output",required=True);args=p.parse_args()
    output=Path(args.output).resolve();output.mkdir(parents=True,exist_ok=False)
    reports=[run_case("corrections",edge_fixture(),output)]
    for seed in (42,43,44):
        reports.append(run_case(f"peak-{seed}",make_fixture("peak",seed,3,6,0,.1),output))
    (output/"parity-report.json").write_text(json.dumps(reports,indent=2))
