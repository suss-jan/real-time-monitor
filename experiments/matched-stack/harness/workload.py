"""Deterministic synthetic source facts; rates are work orders per minute."""
import random
from .constants import RATES, STEP

# Build one seeded workload shared by all stacks, with parent-level delayed work orders.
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
