"""Matched three-table monitoring core. One ingestion writer."""
import heapq
import time
import sqlite3

# Return epoch milliseconds for event correlation across processes.
def epoch_ms():
    return time.time_ns()/1_000_000

class Source:
    # Initialize this object's state; no monitoring work is performed until data is read or applied.
    def __init__(self,path):
        from pathlib import Path
        self.db=sqlite3.connect(Path(path).resolve().as_uri()+"?mode=ro",uri=True,check_same_thread=False,timeout=1)
        self.offsets=[0,0,0]
    # Read a consistent clock and three source tables in one read-only transaction; return candidate offsets.
    def read(self,full):
        self.db.execute("BEGIN")
        try:
            tick=self.db.execute("SELECT tick FROM clock").fetchone()[0]
            tables=[]; offsets=[]
            for name,offset in zip(("parent","schedule","child"),self.offsets):
                rows=self.db.execute(f"SELECT rowid,* FROM {name} WHERE rowid>? ORDER BY rowid",(0 if full else offset,)).fetchall()
                tables.append([r[1:] for r in rows])
                offsets.append(rows[-1][0] if rows else offset)
            self.db.commit()
            return tick,tables,offsets
        except Exception:
            self.db.rollback()
            raise

class Target:
    # Initialize this object's state; no monitoring work is performed until data is read or applied.
    def __init__(self):
        self.qty=0
        self.expected=0
        self.generated=0
        self.children={}
        self.schedules={}
        self.row=None
        self.open=False

class Engine:
    # Initialize this object's state; no monitoring work is performed until data is read or applied.
    def __init__(self):
        self.targets={}
        self.owners={}
        self.schedule_owners={}
        self.pending=[]
        self.tick=-1
        self.revision=0
        self.snapshot={"revision":0,"tick":0,"rows":[]}
    # Get or initialize a target; observations can arrive before the parent.
    def target(self,key):
        if key not in self.targets:self.targets[key]=Target()
        return self.targets[key]
    # Validate the batch, replace corrected observations, drain due items, then emit changed rows and alert transitions.
    def apply(self,tick,tables):
        parents,schedules,children=tables
        if tick<self.tick:
            raise ValueError("clock regression")
        dirty=set(); seen=[]
        for key,qty in parents:
            if qty<=0: raise ValueError("invalid parent")
        for records,owners in ((schedules,self.schedule_owners),(children,self.owners)):
            claims={}
            for key,p,at,qty in records:
                if qty<=0 or owners.get(key,p)!=p or claims.get(key,p)!=p:
                    raise ValueError("invalid observation")
                claims[key]=p
        for key,qty in parents:
            t=self.target(key)
            if t.qty!=qty:
                t.qty=qty;dirty.add(key)
        for records,owners,is_schedule in ((schedules,self.schedule_owners,True),(children,self.owners,False)):
            for key,p,at,qty in records:
                t=self.target(p)
                entries=t.schedules if is_schedule else t.children
                old=entries.get(key)
                if old==(at,qty): continue
                owners[key]=p
                attr="expected" if is_schedule else "generated"
                if old and old[0]<=self.tick:
                    setattr(t,attr,getattr(t,attr)-old[1])
                entries[key]=(at,qty)
                if at<=self.tick:
                    setattr(t,attr,getattr(t,attr)+qty)
                else:
                    heapq.heappush(self.pending,(at,p,key,is_schedule,qty))
                if not is_schedule and old is None: seen.append(key)
                dirty.add(p)
        # Stale pending entries can arise after corrections. For the same ID/time/qty
        # repeated corrections, deduplicate effective application at drain.
        applied=set()
        while self.pending and self.pending[0][0]<=tick:
            at,p,key,is_schedule,qty=heapq.heappop(self.pending)
            t=self.targets[p]
            entries=t.schedules if is_schedule else t.children
            identity=(p,key,is_schedule)
            if entries.get(key)!=(at,qty) or identity in applied: continue
            applied.add(identity)
            attr="expected" if is_schedule else "generated"
            setattr(t,attr,getattr(t,attr)+qty)
            dirty.add(p)
        self.tick=tick
        changed=[];alerts=[]
        for p in sorted(dirty):
            t=self.targets[p]
            if not t.qty: continue
            shortfall=100.0*(t.expected-t.generated)/t.qty if t.expected else None
            opened=shortfall is not None and shortfall>=10
            row=dict(id=p,qty=t.qty,expected=t.expected,generated=t.generated,
                     childCount=len(t.children),shortfall=shortfall,open=opened)
            if opened!=t.open:
                alerts.append(dict(id=p,state="Open" if opened else "Cleared",tick=tick))
                t.open=opened
            if row!=t.row:
                t.row=row;changed.append(row)
        self.revision+=1
        self.snapshot=dict(revision=self.revision,tick=tick,rows=[t.row for t in self.targets.values() if t.row is not None])
        return dict(revision=self.revision,tick=tick,rows=changed,alerts=alerts,children=sorted(seen))
