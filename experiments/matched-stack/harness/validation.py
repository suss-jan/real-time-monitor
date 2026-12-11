"""Independent brute-force reference and row comparison; never reuse candidate caches."""
import math

# Recompute expected rows and open alerts at every source tick using raw facts.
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

# Compare IDs, quantities, alert status and shortfall (with explicit float tolerance).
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
