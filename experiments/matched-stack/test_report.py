import json,tempfile,unittest
from pathlib import Path
from report import atomic_json,state,html_report,write_report,clock_diagnostics

class ReportTests(unittest.TestCase):
    def test_clock_diagnostics_preserve_rejections(self):
        def probe(t, offset):
            return dict(browser_ms=t+offset,host_mid_ms=t,offset_ms=offset,
                        round_trip_ms=1,lower_ms=offset-.5,upper_ms=offset+.5)
        raw=dict(before=probe(0,0),during=[dict(probe=probe(5000,10))],after=probe(10000,10))
        result=clock_diagnostics(dict(results=[dict(stack="python-ws",browser_clock_offset_probes=[raw])]))[0]
        self.assertEqual(result["status"],"unstable")
        self.assertEqual(len(result["rejected_intervals"]),1)
        self.assertEqual(result["rejected_intervals"][0]["separation_ms"],9)
        self.assertEqual(raw["during"][0]["probe"]["offset_ms"],10)

    def test_offline_and_live(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)
            atomic_json(p/"summary.json",{"results":[],"commit":"</script><script>alert(1)</script>"})
            atomic_json(p/"live.json",{"phase":"complete"})
            self.assertEqual(state(p)["live"]["phase"],"complete")
            text=write_report(p).read_text()
            self.assertIn("Backend performance evaluation",text)
            self.assertIn("\\u003c/script",text)
            self.assertNotIn("</script><script>alert(1)",text)
            self.assertNotIn("__DATA__",text)
            self.assertIn("liveMode=true",html_report(state(p),True))
if __name__=="__main__":unittest.main()
