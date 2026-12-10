from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from benchmarks.run_benchmark import distribution, summarize

class ReportTests(unittest.TestCase):
    def test_percentile_empty_and_nearest_rank(self):
        self.assertEqual(distribution([])["p99"],None)
        self.assertEqual(distribution([10,20,30,40])["p50"],20)
        self.assertEqual(distribution([10,20,30,40])["p95"],40)

    def test_join_first_receipt_and_missing_records(self):
        with tempfile.TemporaryDirectory() as folder:
            db=Path(folder)/"source.db"
            with sqlite3.connect(db) as conn:
                conn.execute("CREATE TABLE work_order(workorder_id TEXT, available_at TEXT)")
                conn.executemany("INSERT INTO work_order VALUES (?,?)",[
                    ("a","1970-01-01T00:00:01.100Z"),("b","1970-01-01T00:00:01.200Z"),
                    ("outside","1970-01-01T00:00:02.000Z")])
            client={"index":0,"first":{"a":1125},"gaps":0,"duplicates":0,"closed":False,
                    "messages":1,"payloadBytes":100,"alertUpdates":0}
            profile={"seconds":1,"workorders_per_second":2}
            raw={"start":1000,"end":2000,"clients":[client]}
            report=summarize(db,raw,profile)
            self.assertEqual(report["committed_in_window"],2)
            self.assertEqual(report["clients"][0]["receipt_latency_ms"]["p50"],25)
            self.assertEqual(report["clients"][0]["missing"],1)
            self.assertFalse(report["correctness_pass"])
            client["first"]["b"]=1240
            self.assertTrue(summarize(db,raw,profile)["correctness_pass"])
