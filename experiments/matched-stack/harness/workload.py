"""Deterministic synthetic source facts; rates are work orders per minute."""
import random
from fractions import Fraction
from .constants import RATES, STEP, MARKET_OPEN, MARKET_RATES, MARKET_BURST_COUNT, MARKET_BURST_MS

def market_arrivals(warm, measure, burst_count, burst_ms, rates):
    """Return (tick, opening flag) arrivals; integrate piecewise-linear rates exactly."""
    duration = measure * 1000
    knots = len(rates) - 1
    segment_width = Fraction(duration, knots)
    def cumulative(t):
        # Integral of rate (orders/min) over elapsed milliseconds.
        segment = min(knots - 1, int(t / segment_width))
        offset = t - segment * segment_width
        completed = sum((rates[i] + rates[i+1]) * segment_width / 2 for i in range(segment))
        partial = rates[segment] * offset + (rates[segment+1] - rates[segment]) * offset**2 / (2 * segment_width)
        return int((completed + partial) / 60000)
    arrivals = []
    for t in range(STEP, warm * 1000 + 1, STEP):
        count = 1000 * t // 60000 - 1000 * (t - STEP) // 60000
        arrivals.extend([(t, False)] * count)
    for t in range(STEP, duration + 1, STEP):
        background = cumulative(t) - cumulative(t - STEP)
        opening = burst_count * min(t, burst_ms) // burst_ms - burst_count * min(t - STEP, burst_ms) // burst_ms
        arrivals.extend([(warm * 1000 + t, True)] * opening)
        arrivals.extend([(warm * 1000 + t, False)] * background)
    return arrivals

def measured_count(fixture):
    """Exact offered child count, including an opening burst when present."""
    lo = fixture["warm"] * 1000
    hi = lo + fixture["measure"] * 1000
    return sum(len(b["child"]) for b in fixture["batches"] if lo < b["tick"] <= hi)


# Build one seeded workload shared by all stacks, with parent-level delayed work orders.
def make_fixture(profile,seed,warm,measure,recovery,exception_rate, *, opening_burst_orders=MARKET_BURST_COUNT, opening_burst_ms=MARKET_BURST_MS, rate_profile=MARKET_RATES):
    rng=random.Random(seed)
    total=(warm+measure+recovery)*1000
    batches=[dict(tick=t,parent=[],schedule=[],child=[]) for t in range(0,total+STEP,STEP)]
    if profile == MARKET_OPEN:
        if recovery: raise ValueError("market-open has no additional source replay phase")
        arrivals = market_arrivals(warm, measure, opening_burst_orders, opening_burst_ms, rate_profile)
    else:
        phases=[(0,warm*1000,2000 if profile=="burst" else RATES[profile]),
                (warm*1000,(warm+measure)*1000,RATES[profile]),
                ((warm+measure)*1000,total,2000 if profile=="burst" else RATES[profile])]
        arrivals=[]
        for lo,hi,rate in phases:
            for tick in range(lo+STEP,hi+1,STEP):
                count=rate*(tick-lo)//60000-rate*(tick-lo-STEP)//60000
                arrivals.extend([(tick, False)]*count)
    children=[t for t, _ in arrivals]
    opening_ids=[]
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
            if arrivals[start+j][1]: opening_ids.append(key)
    fixture=dict(profile=profile,seed=seed,warm=warm,measure=measure,recovery=recovery,
                 exception_rate=exception_rate,step=STEP,batches=batches)
    if profile == MARKET_OPEN:
        fixture.update(opening_ids=opening_ids, opening_burst_ms=opening_burst_ms,
                       rate_profile=list(rate_profile), market_start="09:00")
    return fixture
