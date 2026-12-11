"""Same-host wall-clock checks and time-local browser clock calibration."""
import asyncio
import math
import time
from bisect import bisect_right

RTT_LIMIT_MS = 5
MAX_GAP_MS = 15_000
# Local bounds plus 1 ms quantization/scheduling allowance and 200 ppm drift.
DRIFT_PPM = 200
STEP_ALLOWANCE_MS = 1

def now() -> float:
    return time.time_ns() / 1e6

def host_clock_sample():
    """Compare host epoch with monotonic time; backend and lightweight clients use host epoch."""
    a=time.perf_counter_ns()/1e6
    wall=now()
    b=time.perf_counter_ns()/1e6
    return dict(wall_ms=wall,monotonic_ms=(a+b)/2,uncertainty_ms=(b-a)/2)

def host_clock_quality(samples):
    """Detect observed discontinuities, not slow NTP slew; never repair a clock step silently."""
    jumps=[]
    for a,b in zip(samples,samples[1:]):
        elapsed=b["monotonic_ms"]-a["monotonic_ms"]
        shift=b["wall_ms"]-a["wall_ms"]-elapsed
        tolerance=5+max(0,elapsed)*DRIFT_PPM/1e6+a["uncertainty_ms"]+b["uncertainty_ms"]
        if elapsed<0 or abs(shift)>tolerance:jumps.append(dict(wall_ms=b["wall_ms"],shift_ms=shift))
    status="unavailable" if len(samples)<2 else "unstable" if jumps else "stable"
    return dict(status=status,jumps=jumps,sample_count=len(samples),
                max_step_ms=max((abs(j["shift_ms"]) for j in jumps),default=0))

async def browser_clock_probe(page):
    """Choose the narrowest valid round trip; retain both clock coordinates and bounds."""
    samples=[]
    for _ in range(7):
        a=now();m=time.perf_counter_ns()/1e6
        try:b=await asyncio.wait_for(page.evaluate("performance.timeOrigin+performance.now()"),1)
        except Exception:return None
        c=now();elapsed=time.perf_counter_ns()/1e6-m
        if c>=a and abs(c-a-elapsed)<=1:
            samples.append(dict(browser_ms=b,host_mid_ms=(a+c)/2,
                                offset_ms=b-(a+c)/2,round_trip_ms=elapsed,
                                lower_ms=b-c,upper_ms=b-a))
    return min(samples,key=lambda s:s["upper_ms"]-s["lower_ms"],default=None)

def _valid(p):
    return isinstance(p,dict) and all(isinstance(p.get(k),(int,float)) and math.isfinite(p[k])
           for k in ("browser_ms","host_mid_ms","offset_ms","round_trip_ms","lower_ms","upper_ms")) and (
           p["round_trip_ms"]>=0 and p["lower_ms"]<=p["offset_ms"]<=p["upper_ms"])

class BrowserCalibration:
    """Piecewise-linear estimate of browser-minus-host offset, between valid probes.
    No extrapolation beyond the probe span and no correction across an observed jump.
    """
    def __init__(self, clock):
        raw=[clock.get("before"),*(x.get("probe") for x in clock.get("during",[])),clock.get("after")]
        valid=[p for p in raw if _valid(p)]
        self.points=[p for p in valid if p["round_trip_ms"]<=RTT_LIMIT_MS and p["upper_ms"]-p["lower_ms"]<=RTT_LIMIT_MS]
        self.times=[p["browser_ms"] for p in self.points]
        self.max_shift=max((p["offset_ms"] for p in valid),default=0)-min((p["offset_ms"] for p in valid),default=0)
        self.max_rtt=max((p["round_trip_ms"] for p in valid),default=None)
        self.missing=len(raw)-len(valid)
        self.wide=len(valid)-len(self.points)
        self.gaps=[];self.steps=[];self.errors=[]
        for a,b in zip(self.points,self.points[1:]):
            dt=b["browser_ms"]-a["browser_ms"]
            if dt<=0 or dt>MAX_GAP_MS:self.gaps.append(dt)
            separation=max(0,b["lower_ms"]-a["upper_ms"],a["lower_ms"]-b["upper_ms"])
            allowance=STEP_ALLOWANCE_MS+max(0,dt)*DRIFT_PPM/1e6
            if separation>allowance:self.steps.append(separation)
            # Conservative diagnostic envelope for interpolation; not a proven bound on unobserved drift.
            self.errors.append(max((a["upper_ms"]-a["lower_ms"])/2,(b["upper_ms"]-b["lower_ms"])/2)+allowance)
        endpoints=bool(raw and self.points and self.points[0] is raw[0] and self.points[-1] is raw[-1])
        self.status=("unavailable" if len(self.points)<2 or not clock.get("during") or not endpoints
                     else "unstable" if self.steps else "insufficient_coverage" if self.gaps else "calibrated")
        self.max_error_ms=max(self.errors,default=None)

    def to_host(self, browser_ms):
        if self.status!="calibrated" or not self.times[0]<=browser_ms<=self.times[-1]:
            return None
        index=min(bisect_right(self.times,browser_ms)-1,len(self.points)-2)
        a,b=self.points[index:index+2]
        weight=(browser_ms-a["browser_ms"])/(b["browser_ms"]-a["browser_ms"])
        offset=a["offset_ms"]+weight*(b["offset_ms"]-a["offset_ms"])
        return browser_ms-offset

def clock_quality(clocks, host=None):
    """Calibrate each browser independently and report evidence rather than global intersection."""
    calibrations=[BrowserCalibration(c) for c in clocks]
    statuses=[c.status for c in calibrations]
    status=next((s for s in ("unstable","insufficient_coverage","unavailable") if s in statuses),
                "calibrated" if calibrations else "unavailable")
    host=host or dict(status="unavailable")
    return dict(status=status,host_status=host["status"],host=host,
                missing_probes=sum(c.missing for c in calibrations),
                rejected_wide_probes=sum(c.wide for c in calibrations),
                max_offset_shift_ms=max((c.max_shift for c in calibrations if c.points),default=None),
                max_round_trip_ms=max((c.max_rtt for c in calibrations if c.max_rtt is not None),default=None),
                max_calibration_uncertainty_ms=max((c.max_error_ms for c in calibrations if c.max_error_ms is not None),default=None),
                probe_count=sum(len(c.points) for c in calibrations),round_trip_limit_ms=RTT_LIMIT_MS,
                max_probe_gap_ms=MAX_GAP_MS,drift_allowance_ppm=DRIFT_PPM)

async def sample_during(pages,clocks,tick):
    for index,probe in enumerate(await asyncio.gather(*(browser_clock_probe(p) for p in pages))):
        clocks[index]["during"].append(dict(tick=tick,probe=probe))
