"""Regression tests for the market-open profile; no 30-minute wall-clock replay required."""
import unittest
from pathlib import Path
from harness.config import parse_args
from harness.workload import make_fixture, measured_count
from harness.validation import oracle, sparse_oracle
from harness.metrics import summarize, market_summary
from harness.clients import Client

class MarketOpenTests(unittest.TestCase):
    def test_full_fixture(self):
        args=parse_args(["--config",str(Path(__file__).with_name("market_open.toml"))])
        self.assertEqual((args.seconds,args.repetitions,args.sessions), (1800,1,[30]))
        f=make_fixture("market_open",42,20,1800,0,.1)
        self.assertEqual(measured_count(f),95000)
        self.assertEqual(len(set(f["opening_ids"])),10000)
        ids=set(f["opening_ids"])
        self.assertEqual(sum(row[0] in ids for b in f["batches"] if 20000<b["tick"]<=21000 for row in b["child"]),10000)
        states,final,rows=sparse_oracle(f)
        self.assertEqual(sum(r["childCount"] for r in final.values()),95333)
        self.assertFalse(states[max(states)])
        self.assertTrue(all(r["expected"]==r["generated"]==r["qty"] for r in final.values()))

    def test_sparse_matches_brute_force(self):
        f=make_fixture("market_open",42,3,6,0,.4,opening_burst_orders=1000)
        expected,final,full=oracle(f)
        states,actual,sparse=sparse_oracle(f)
        self.assertEqual(states,expected);self.assertEqual(actual,final)
        for tick in full:
            self.assertEqual(sparse[tick],full[tick])
            before=max(0,tick-300)
            self.assertEqual(sparse.changed_between(before,tick),
                             {k:r for k,r in full[tick].items() if full[before].get(k)!=r})

    def test_opening_metrics_and_minute_cohorts(self):
        f=make_fixture("market_open",42,3,2,0,0,opening_burst_orders=20,rate_profile=[0,0])
        states,final,rows=sparse_oracle(f)
        commits={};events=[];clock_commits={}
        previous=0;revision=0;window_start=3000
        for b in f["batches"][1:]:
            tick=b["tick"];revision+=1;clock_commits[tick]=tick
            children=[r[0] for r in b["child"]]
            if tick>3000: commits.update((k,(tick,tick,tick)) for k in children)
            events.append(dict(revision=revision,tick=tick,at=tick+4,readAt=tick+2,
                readyAt=tick+3,rows=list(rows.changed_between(previous,tick).values()),
                alerts=[dict(id=k,state="Open") for k in states[tick]-states[previous]]+
                       [dict(id=k,state="Cleared") for k in states[previous]-states[tick]],
                children=children,wireBytes=1))
            previous=tick
        c=dict(initialTick=0,events=events,gaps=0,duplicates=0,error=None)
        result=summarize(c,commits,clock_commits,states,rows,3000,5000,False,3000,5000,opening_ids=set(f["opening_ids"]))
        self.assertEqual(result["missing"],0)
        self.assertEqual(result["intermediate_row_mismatch_batches"],0)
        self.assertEqual(result["alert_transition_mismatch_batches"],0)
        self.assertEqual(result["opening"]["mapped_complete_ms"],1002)
        self.assertEqual(result["opening"]["received_complete_ms"],1004)
        m=market_summary(f,[result],[],[],commits,window_start)
        self.assertEqual(m["opening"]["committed"],20)
        self.assertEqual(m["minutes"][0]["offered"],20)
        self.assertEqual(m["minutes"][0]["t1_p95"],2)

    def test_client_evidence_does_not_hide_mismatches(self):
        shared={};a=Client("python-ws",shared);b=Client("python-ws",shared);c=Client("python-ws",shared)
        for client in (a,b,c):client.rev=0
        delta=dict(revision=1,tick=100,readAt=1,readyAt=2,children=["a"],alerts=[],rows=[{"qty":1}])
        a.accept(delta,3);b.accept(dict(delta,rows=[{"qty":1}]),4)
        c.accept(dict(delta,rows=[{"qty":2}]),5)
        self.assertIs(a.events[0]["rows"],b.events[0]["rows"])
        self.assertNotEqual(a.events[0]["rows"],c.events[0]["rows"])
        self.assertEqual(b.events[0]["at"],4)

if __name__=="__main__":unittest.main()
