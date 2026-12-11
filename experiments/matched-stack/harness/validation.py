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


class SparseRows:
    """Read-only history of changed reference rows, rather than full snapshots at every tick."""
    def __init__(self, changes, histories, step):
        self.changes, self.histories, self.step = changes, histories, step
        self.cache = {}

    def row_at(self, key, tick):
        from bisect import bisect_right
        ticks, rows = self.histories[key]
        index = bisect_right(ticks, tick) - 1
        return rows[index] if index >= 0 else None

    def __getitem__(self, tick):
        return {key: row for key in self.histories if (row := self.row_at(key, tick)) is not None}

    def changed_between(self, previous, current):
        """Compare endpoint states even if several source ticks were skipped by a poll."""
        pair = previous, current
        if pair not in self.cache:
            dirty = set()
            for tick in range(previous + self.step, current + 1, self.step):
                dirty.update(self.changes.get(tick, {}))
            self.cache[pair] = {key: row for key in dirty
                                if (row := self.row_at(key, current)) != self.row_at(key, previous)}
        return self.cache[pair]


def sparse_oracle(fixture):
    """Independent reference for long replays: brute-force sums per affected parent/time.
    Build an offline calendar from source facts, not the candidate heap or running totals.
    """
    parents, schedules, children, affected = {}, {}, {}, {}
    changes, histories, states, current, opened = {}, {}, {}, {}, set()
    last = fixture["batches"][-1]["tick"]
    def mark(tick, parent):
        if tick <= last:
            affected.setdefault(tick, set()).add(parent)
    for batch in fixture["batches"]:
        tick = batch["tick"]
        for p, qty in batch["parent"]:
            parents[p] = (tick, qty)
            mark(tick, p)
        for records, table in ((batch["schedule"], schedules), (batch["child"], children)):
            for key, p, due, qty in records:
                table.setdefault(p, []).append((tick, due, qty))
                mark(tick, p)
                mark(max(tick, due), p)
    for batch in fixture["batches"]:
        tick = batch["tick"]
        updated = {}
        for p in affected.get(tick, ()):
            if p not in parents or parents[p][0] > tick:
                continue
            qty = parents[p][1]
            expected = sum(q for arrival, due, q in schedules.get(p, ()) if arrival <= tick and due <= tick)
            generated = sum(q for arrival, due, q in children.get(p, ()) if arrival <= tick and due <= tick)
            count = sum(arrival <= tick for arrival, _, _ in children.get(p, ()))
            shortfall = 100 * (expected - generated) / qty if expected else None
            is_open = shortfall is not None and shortfall >= 10
            row = dict(id=p, qty=qty, expected=expected, generated=generated,
                       childCount=count, shortfall=shortfall, open=is_open)
            if row != current.get(p):
                updated[p] = current[p] = row
                ticks, rows = histories.setdefault(p, ([], []))
                ticks.append(tick); rows.append(row)
            if is_open: opened.add(p)
            else: opened.discard(p)
        if updated: changes[tick] = updated
        states[tick] = opened.copy()
    return states, current, SparseRows(changes, histories, fixture["step"])
