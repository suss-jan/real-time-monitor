"""Wall-clock timestamps and browser clock-bound diagnostics."""
import asyncio
import math
import time

def now() -> float:
    return time.time_ns() / 1e6

# Estimate browser/runner clock offset bounds from seven round trips; reject clock jumps.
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

# Classify clock evidence; missing or inconsistent bounds cannot support cross-clock ranking.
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

# Append one timed browser clock probe per active page.
async def sample_during(pages,clocks,tick):
    for index,probe in enumerate(await asyncio.gather(*(browser_clock_probe(p) for p in pages))):
        clocks[index]["during"].append(dict(tick=tick,probe=probe))
