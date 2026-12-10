from contextlib import closing
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sqlite3
import tempfile
import unittest
from config import load_config
from generator import Simulation, allocation, run
from scheduler import stamp
from storage import prepare_database

NOW = datetime(2030, 1, 2, tzinfo=timezone.utc)
CONFIG = Path(__file__).with_name("config.yaml")


class LoadTests(unittest.TestCase):
    def test_fractional_rate_budget(self):
        self.assertEqual(sum(allocation(17, i*100, (i+1)*100) for i in range(10)),17)

    def test_dynamic_targets_schedules_children_and_clock(self):
        c = load_config(CONFIG)
        c = replace(c, targets=replace(c.targets, initial_count=2, arrivals_per_second=1),
                    schedule=replace(c.schedule, points_per_target=2, interval_ms=100),
                    workorders=replace(c.workorders, target_rate_per_second=100, children_per_schedule=2,
                                       early_max_ms=0, late_probability=0, missing_probability=0,
                                       visibility_delay_ms=0), market_data=replace(c.market_data, enabled=True))
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/"demo.db"
            with closing(prepare_database(path, True, "fictional-session-test", stamp(NOW))) as db:
                s = Simulation(c, db, "fictional-session-test")
                s.tick(0,0,NOW,initial=True)
                for tick in range(100,1300,100):
                    s.tick(tick,tick-100,NOW+timedelta(milliseconds=tick))
                self.assertEqual(db.execute("SELECT count(*) FROM target").fetchone()[0],3)
                self.assertEqual(db.execute("SELECT count(*) FROM work_order").fetchone()[0],12)
                self.assertEqual(db.execute("PRAGMA foreign_key_check").fetchall(),[])
                self.assertEqual(db.execute("SELECT count(*) FROM market_price").fetchone()[0],24)
                self.assertEqual(db.execute("SELECT count(*) FROM (SELECT target_id FROM expected_schedule GROUP BY target_id HAVING SUM(expected_qty) != (SELECT qty FROM target WHERE target.target_id=expected_schedule.target_id))").fetchone()[0],0)
                self.assertEqual(db.execute("SELECT count(*) FROM (SELECT schedule_id FROM work_order GROUP BY schedule_id HAVING SUM(quantity) != (SELECT expected_qty FROM expected_schedule WHERE expected_schedule.schedule_id=work_order.schedule_id))").fetchone()[0],0)
                self.assertEqual(db.execute("SELECT as_of FROM source_clock").fetchone()[0],stamp(NOW+timedelta(milliseconds=1200)))
                s.finish()
            with closing(prepare_database(path, True, "fictional-session-next", stamp(NOW))) as db:
                self.assertEqual(db.execute("SELECT count(*) FROM target").fetchone()[0],0)
                self.assertEqual(db.execute("SELECT session_id FROM source_clock").fetchone()[0],"fictional-session-next")

    def test_foreign_database_not_deleted(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/"demo.db"
            with closing(sqlite3.connect(path)) as db:
                db.execute("CREATE TABLE unrelated(x)")
                db.commit()
            with self.assertRaises(RuntimeError):
                prepare_database(path, True, "fictional-session-test", stamp(NOW))
            self.assertTrue(path.exists())

    def test_reset_disabled_preserves_existing_database(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/"demo.db"
            with closing(prepare_database(path,True,"fictional-session-test",stamp(NOW))):
                pass
            with self.assertRaises(FileExistsError):
                prepare_database(path,False,"fictional-session-next",stamp(NOW))

    def test_same_yaml_run_twice_recreates_database(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Path(directory)/"config.yaml"
            config.write_text("""database:
  path: demo.db
  reset_existing: true
simulation:
  duration_seconds: 1
  batch_interval_ms: 100
targets:
  initial_count: 2
  arrivals_per_second: 0
schedule:
  points_per_target: 2
  interval_ms: 100
workorders:
  target_rate_per_second: 100
  children_per_schedule: 2
  early_max_ms: 0
  late_probability: 0
  missing_probability: 0
  visibility_delay_ms: 0
""")
            sessions = []
            for _ in range(2):
                run(config)
                with closing(sqlite3.connect(Path(directory)/"demo.db")) as db:
                    sessions.append(db.execute("SELECT session_id FROM source_clock").fetchone()[0])
                    self.assertEqual(db.execute("SELECT count(*) FROM target").fetchone()[0],2)
                    self.assertEqual(db.execute("SELECT count(*) FROM work_order").fetchone()[0],8)
            self.assertNotEqual(*sessions)

    def test_open_writer_sidecars_prevent_reset(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/"demo.db"
            with closing(prepare_database(path,True,"fictional-session-test",stamp(NOW))):
                with self.assertRaises(RuntimeError):
                    prepare_database(path,True,"fictional-session-next",stamp(NOW))

    def test_balanced_functional_profile_produces_mixed_monitoring_conditions(self):
        c = load_config(CONFIG)
        c = replace(c, simulation=replace(c.simulation, seed=42),
                    targets=replace(c.targets, initial_count=10, arrivals_per_second=5,
                                    min_quantity=10000, max_quantity=100000),
                    schedule=replace(c.schedule, points_per_target=10, interval_ms=1000),
                    workorders=replace(c.workorders, target_rate_per_second=150, children_per_schedule=2,
                                       early_max_ms=100, late_probability=.1, late_max_ms=3000,
                                       missing_probability=.02, visibility_delay_ms=100),
                    market_data=replace(c.market_data, enabled=False))
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/"demo.db"
            with closing(prepare_database(path, True, "fictional-session-test", stamp(NOW))) as db:
                s = Simulation(c, db, "fictional-session-test")
                s.tick(0, 0, NOW, initial=True)
                for tick in range(100, 45100, 100):
                    s.tick(tick, tick-100, NOW+timedelta(milliseconds=tick))
                asof = stamp(NOW+timedelta(seconds=45))
                rows = db.execute("""
                    SELECT t.qty,
                      (SELECT COALESCE(SUM(expected_qty),0) FROM expected_schedule e
                       WHERE e.target_id=t.target_id AND e.expected_at<=?),
                      (SELECT COALESCE(SUM(quantity),0) FROM work_order w WHERE w.target_id=t.target_id)
                    FROM target t
                """, (asof,)).fetchall()
                evaluated = [100*(expected-generated)/qty for qty,expected,generated in rows if expected>0]
                late = sum(v>=10 for v in evaluated)
                self.assertGreater(late,0)
                self.assertLess(late,len(evaluated)/2)
                self.assertGreater(sum(generated<qty for qty,_,generated in rows),0)
