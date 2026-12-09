from pathlib import Path
import sqlite3
import tempfile
import unittest

from generator import apply_until, create_database, make_events, stamp, DURATION_SECONDS


class GeneratorTests(unittest.TestCase):
    def test_deterministic_fictional_facts(self):
        first = make_events(24)
        self.assertEqual(first, make_events(24))
        self.assertNotEqual(first, make_events(24, seed=43))
        self.assertEqual(sum(e.table == "target" for e in first), 24)
        self.assertTrue(all(e.values[0].startswith("DEMO-") for e in first))

    def test_schedule_and_read_only_source(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "new.db"
            events = make_events(12)
            conn = create_database(path)
            cursor = apply_until(conn, events, 0, DURATION_SECONDS + 120)
            self.assertEqual(cursor, len(events))
            self.assertEqual(conn.execute("PRAGMA foreign_key_check").fetchall(), [])
            self.assertEqual(conn.execute("""
                SELECT COUNT(*) FROM (
                    SELECT t.target_id FROM target t JOIN expected_schedule s USING (target_id)
                    GROUP BY t.target_id HAVING SUM(s.expected_qty) != t.qty
                )
            """).fetchone()[0], 0)
            self.assertEqual(conn.execute("SELECT completed FROM source_clock").fetchone()[0], 1)
            reader = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)
            try:
                self.assertEqual(reader.execute("SELECT COUNT(*) FROM target").fetchone()[0], 12)
                with self.assertRaises(sqlite3.OperationalError):
                    reader.execute("DELETE FROM target")
            finally:
                reader.close()
                conn.close()
            with self.assertRaises(FileExistsError):
                create_database(path)

    def test_late_arrival_is_visible_only_after_delay(self):
        with tempfile.TemporaryDirectory() as directory:
            conn = create_database(Path(directory) / "late.db")
            events = make_events(6, enriched=False)
            cursor = apply_until(conn, events, 0, 30 * 60 + 10)
            parent = "DEMO-T-000001"
            first = parent + "-S0-W0"
            second = parent + "-S0-W1"
            self.assertIsNone(conn.execute("SELECT 1 FROM work_order WHERE workorder_id=?", (first,)).fetchone())
            self.assertIsNotNone(conn.execute("SELECT 1 FROM work_order WHERE workorder_id=?", (second,)).fetchone())
            apply_until(conn, events, cursor, 30 * 60 + 120)
            generated, available = conn.execute(
                "SELECT generated_at, available_at FROM work_order WHERE workorder_id=?", (first,)
            ).fetchone()
            self.assertLess(generated, available)
            self.assertLess(generated, stamp(30 * 60 + 5))
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM market_price").fetchone()[0], 0)
            conn.close()


if __name__ == "__main__":
    unittest.main()
