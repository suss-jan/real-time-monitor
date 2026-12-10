import unittest
from engine import Engine, Source
from pathlib import Path
import sqlite3
import tempfile

T0="2030-01-01T00:00:00.000Z"
T1="2030-01-01T00:00:01.000Z"
T2="2030-01-01T00:00:02.000Z"
P=("T","FICT","HK","TWAP","Buy",1000,T0)
S=("S","T",T1,500)
W=("W","T","S",500,20.0,"New",T1)
def batch(parents=(),schedules=(),children=()):
    return dict(target=parents,expected_schedule=schedules,work_order=children)

class EngineTests(unittest.TestCase):
    def test_time_driven_alert_and_recovery(self):
        e=Engine()
        e.apply("s",T0,batch([P],[S]))
        self.assertEqual(e.snapshot["orders"][0]["expectedQuantity"],0)
        d=e.apply("s",T1,batch())
        self.assertEqual(d["alerts"][0]["state"],"Open")
        self.assertEqual(d["alerts"][0]["observedValue"],50)
        d=e.apply("s",T2,batch(children=[W]))
        self.assertEqual(d["alerts"][0]["clearReason"],"Recovered")
        self.assertEqual(e.snapshot["orders"][0]["generatedQuantity"],500)
    def test_duplicates_and_corrections(self):
        e=Engine()
        e.apply("s",T1,batch([P],[S],[W]))
        d=e.apply("s",T1,batch(children=[W]))
        self.assertEqual(d["upserts"],[])
        corrected=(*W[:3],200,*W[4:])
        e.apply("s",T2,batch(children=[corrected]))
        self.assertEqual(e.snapshot["orders"][0]["generatedQuantity"],200)
        self.assertEqual(e.snapshot["dashboard"]["late"],1)
    def test_session_reset_and_clock_regression(self):
        e=Engine()
        e.apply("s",T1,batch([P],[S],[W]))
        with self.assertRaises(ValueError):
            e.apply("s",T0,batch())
        e.apply("next",T0,batch())
        self.assertEqual(e.snapshot["dashboard"]["total"],0)
        self.assertEqual(e.snapshot["revision"],1)
    def test_missing_schedule_and_orphan(self):
        e=Engine()
        e.apply("s",T0,batch(children=[W]))
        self.assertEqual(e.snapshot["orders"],[])
        e.apply("s",T1,batch([P]))
        self.assertEqual(e.snapshot["orders"][0]["monitoringStatus"],"Not evaluated")
        self.assertEqual(e.snapshot["orders"][0]["generatedQuantity"],500)
    def test_ownership_rejected(self):
        e=Engine()
        e.apply("s",T1,batch([P],[S],[W]))
        with self.assertRaises(ValueError):
            e.apply("s",T2,batch(children=[(W[0],"Other",*W[2:])]))
        self.assertEqual(e.snapshot["orders"][0]["generatedQuantity"],500)

if __name__=="__main__":
    unittest.main()
