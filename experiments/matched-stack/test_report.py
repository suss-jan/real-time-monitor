import json,tempfile,unittest
from pathlib import Path
from report import atomic_json,state,html_report,write_report

class ReportTests(unittest.TestCase):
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
