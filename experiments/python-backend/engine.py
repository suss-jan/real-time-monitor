"""Base-source alert evaluation slice. Independent synthetic data only.

One writer; per-Target observed facts, incremental effective-time quantities,
and projected summaries/details. No price/lifecycle simulation in this slice.
"""
from dataclasses import dataclass, field
import heapq
import sqlite3
from collections import defaultdict

TABLES = {
    "target": "target_id,symbol,exchange,algo,side,qty,created_at",
    "expected_schedule": "schedule_id,target_id,expected_at,expected_qty",
    "work_order": "workorder_id,target_id,schedule_id,quantity,price,status,generated_at",
}


class Source:
    def __init__(self, path):
        self.db = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=1,
                                  check_same_thread=False)
        self.session = None
        self.offsets = dict.fromkeys(TABLES, 0)

    def read(self, full=False):
        self.db.execute("BEGIN")
        try:
            clocks = self.db.execute("SELECT session_id,as_of FROM source_clock").fetchall()
            if len(clocks) != 1:
                raise ValueError("Expected one source clock")
            session, now = clocks[0]
            full = full or session != self.session
            offsets, facts = {}, {}
            for table, columns in TABLES.items():
                after = 0 if full else self.offsets[table]
                rows = self.db.execute(f"SELECT rowid,{columns} FROM {table} WHERE rowid>? ORDER BY rowid",
                                       (after,)).fetchall()
                offsets[table] = rows[-1][0] if rows else after
                facts[table] = [row[1:] for row in rows]
            self.db.commit()
        except Exception:
            self.db.rollback()
            raise
        return session, now, facts, offsets

    def accept(self, session, offsets):
        self.session, self.offsets = session, offsets


@dataclass
class Quantity:
    total: int = 0
    future: dict = field(default_factory=dict)
    heap: list = field(default_factory=list)

    def adjust(self, when, amount, now):
        if now is not None and when <= now:
            self.total += amount
        else:
            if when not in self.future:
                heapq.heappush(self.heap, when)
                self.future[when] = 0
            self.future[when] += amount

    def advance(self, now):
        before = self.total
        while self.heap and self.heap[0] <= now:
            when = heapq.heappop(self.heap)
            self.total += self.future.pop(when, 0)
        return self.total != before


@dataclass
class Target:
    parent: tuple | None = None
    schedules: dict = field(default_factory=dict)
    children: dict = field(default_factory=dict)
    expected: Quantity = field(default_factory=Quantity)
    generated: Quantity = field(default_factory=Quantity)
    version: int = 0
    asof: str | None = None

    def observe(self, record, schedule):
        records = self.schedules if schedule else self.children
        qty = self.expected if schedule else self.generated
        time_idx, qty_idx = (2, 3) if schedule else (6, 3)
        old = records.get(record[0])
        if old == record:
            return False
        if old is not None:
            qty.adjust(old[time_idx], -old[qty_idx], self.asof)
        qty.adjust(record[time_idx], record[qty_idx], self.asof)
        records[record[0]] = record
        self.version += 1
        return True

    def advance(self, now):
        a, b = self.expected.advance(now), self.generated.advance(now)
        self.asof = now
        return a or b


class Engine:
    def __init__(self):
        self.reset(None)

    def reset(self, session):
        self.session, self.now, self.revision = session, None, 0
        self.targets, self.owners, self.sched_owners = {}, {}, {}
        self.rows, self.details, self.alerts, self.versions = {}, {}, {}, {}
        self.snapshot = None

    def apply(self, session, now, facts):
        if session != self.session:
            self.reset(session)
        if self.now is not None and now < self.now:
            raise ValueError("Source clock regressed")
        # Validate ownership and quantities before applying same-session observations.
        children, schedules = {}, {}
        def claim(record_id, owner, existing, pending):
            if not record_id or not owner or existing.get(record_id, owner) != owner or pending.get(record_id, owner) != owner:
                raise ValueError("Conflicting identity")
            pending[record_id] = owner
        for p in facts["target"]:
            if not p[0] or p[5] <= 0:
                raise ValueError("Invalid Target")
        for s in facts["expected_schedule"]:
            if s[3] < 0:
                raise ValueError("Negative schedule")
            claim(s[0], s[1], self.sched_owners, schedules)
        for w in facts["work_order"]:
            if w[3] <= 0:
                raise ValueError("Invalid child")
            claim(w[0], w[1], self.owners, children)
            claim(w[2], w[1], self.sched_owners, schedules)
        self.owners.update(children)
        self.sched_owners.update(schedules)
        dirty = set()
        for p in facts["target"]:
            t = self.targets.setdefault(p[0], Target())
            if t.parent != p:
                t.parent = p
                dirty.add(p[0])
        for table, is_schedule in (("expected_schedule", True), ("work_order", False)):
            for record in facts[table]:
                t = self.targets.setdefault(record[1], Target())
                if t.observe(record, is_schedule):
                    dirty.add(record[1])
        for key, target in self.targets.items():
            if target.advance(now):
                dirty.add(key)
        self.now = now
        rows, details, alerts = [], [], []
        for key in sorted(dirty):
            t = self.targets[key]
            if t.parent is None:
                continue
            p = t.parent
            expected, generated = t.expected.total, t.generated.total
            shortfall = 100.0 * (expected-generated) / p[5] if t.schedules and expected else None
            outcome = "unavailable" if not t.schedules else "na" if not expected else "breached" if shortfall >= 10 else "healthy"
            alert_id = key + ":schedule-shortfall"
            prev = self.alerts.get(alert_id)
            if outcome == "breached" or (outcome in ("healthy", "na") and prev and prev["state"] == "Open"):
                state = "Open" if outcome == "breached" else "Cleared"
                observed = shortfall if shortfall is not None else prev["observedValue"]
                if not prev or prev["state"] != state or prev["observedValue"] != observed:
                    a = dict(alertId=alert_id,targetId=key,ruleId="schedule-shortfall",severity="High",
                             state=state,observedValue=observed,threshold=10,unit="pp",
                             openedAt=now if state=="Open" and (not prev or prev["state"]!="Open") else prev["openedAt"],
                             changedAt=now,clearReason=None if state=="Open" else "Recovered" if outcome=="healthy" else "NoLongerApplicable")
                    self.alerts[alert_id] = a
                    alerts.append(a)
            open_count = int(self.alerts.get(alert_id, {}).get("state") == "Open")
            status = "Late" if outcome=="breached" else "On track" if outcome=="healthy" and not open_count else "Not evaluated"
            row = dict(targetId=key,symbol=p[1],market=p[2],currency="Unknown",strategy=p[3],side=p[4],
                       quantity=p[5],createdAt=p[6],startAt=None,endAt=None,client=None,account=None,flowType=None,
                       orderType=None,limitPrice=None,minParticipationPct=None,maxParticipationPct=None,
                       targetParticipationPct=None,parentStatus=None,expectedQuantity=expected if t.schedules else None,
                       generatedQuantity=generated,shortfallPp=shortfall,childCount=len(t.children),referencePrice=None,
                       marketPrice=None,priceMovePct=None,adverseMovePct=None,totalNotionalUsd=None,
                       monitoringStatus=status,openAlertCount=open_count)
            if self.rows.get(key) != row:
                self.rows[key] = row
                rows.append(row)
            if self.versions.get(key) != t.version:
                detail = dict(targetId=key,
                    workOrders=[dict(workOrderId=w[0],scheduleId=w[2],generatedAt=w[6],quantity=w[3],price=w[4],status=w[5])
                                for w in sorted(t.children.values(),key=lambda w:(w[6],w[0]))],
                    schedule=[dict(scheduleId=s[0],expectedAt=s[2],expectedQuantity=s[3])
                              for s in sorted(t.schedules.values(),key=lambda s:(s[2],s[0]))])
                self.versions[key] = t.version
                self.details[key] = detail
                details.append(detail)
        old = self.snapshot
        projected = list(self.rows.values()) if rows or old is None else old["orders"]
        dashboard = self.dashboard(projected) if rows or old is None else old["dashboard"]
        self.revision += 1
        common = dict(sessionId=session,revision=self.revision,sourceAsOf=now,dashboard=dashboard)
        self.snapshot = dict(**common,coverage="base",orders=projected,
                             details=list(self.details.values()) if details or old is None else old["details"],
                             alerts=list(self.alerts.values()) if alerts or old is None else old["alerts"])
        return dict(**common,upserts=rows,removals=[],details=details,alerts=alerts)

    @staticmethod
    def dashboard(rows):
        def group(field):
            groups = defaultdict(list)
            for row in rows:
                groups[row[field]].append(row)
            return [dict(name=k,total=len(v),late=sum(r["monitoringStatus"]=="Late" for r in v),
                         atRisk=0,alerts=sum(r["openAlertCount"] for r in v)) for k,v in sorted(groups.items())]
        evaluated = sum(r["monitoringStatus"]!="Not evaluated" for r in rows)
        return dict(active=None,total=len(rows),openNotionalUsd=None,totalNotionalUsd=None,
                    late=sum(r["monitoringStatus"]=="Late" for r in rows),atRisk=None,
                    openAlerts=sum(r["openAlertCount"] for r in rows),evaluated=evaluated,
                    onTrackPct=100*sum(r["monitoringStatus"]=="On track" for r in rows)/evaluated if evaluated else None,
                    generationPending=sum(r["generatedQuantity"]<r["quantity"] for r in rows),
                    markets=group("market"),strategies=group("strategy"))
