import asyncio, importlib.util, tempfile, unittest, os
from pathlib import Path
from unittest.mock import AsyncMock
from playwright.async_api import async_playwright
from report import atomic_json,write_report
from run import clock_quality,browser_clock_probe,classify_failure_phases

spec=importlib.util.spec_from_file_location("failure_contract",Path(__file__).parent/"python/failure.py")
failure=importlib.util.module_from_spec(spec);spec.loader.exec_module(failure)
def probe(offset=0,width=1):
    return dict(offset_ms=offset,round_trip_ms=width,lower_ms=offset-width/2,upper_ms=offset+width/2)

class ClockFailureTests(unittest.TestCase):
    def test_clock_consistent_unstable_wide_missing(self):
        def assess(a,b,c):return clock_quality([dict(before=a,during=[dict(tick=100,probe=b)],after=c)])["status"]
        self.assertEqual(assess(probe(),probe(.2),probe(.3)),"consistent_bounds")
        self.assertEqual(assess(probe(),probe(32),probe()),"unstable")
        self.assertEqual(assess(probe(0,6),probe(),probe()),"wide_bounds")
        self.assertEqual(assess(probe(),None,probe()),"unavailable")
        self.assertEqual(clock_quality([dict(before=probe())])["status"],"unavailable")
        self.assertEqual(clock_quality([])["status"],"unavailable")
    def test_probe_exception_is_missing(self):
        page=AsyncMock();page.evaluate.side_effect=RuntimeError("synthetic lost probe")
        self.assertIsNone(asyncio.run(browser_clock_probe(page)))
    def test_failure_contract_and_phases(self):
        for operation,teardown,disconnected,expected in [
            ("publication",False,True,False),("publication",True,True,True),
            ("publication",True,False,False),("ingestion",True,True,False)]:
            e=failure.failure_event(operation,3,RuntimeError(),teardown,disconnected)
            self.assertEqual(e["expected"],expected)
            self.assertEqual(e["revision"],3)
        events=[dict(epoch_ms=t,teardown=False) for t in (1,11,21,31,41,51)]
        self.assertEqual([e["phase"] for e in classify_failure_phases(events,10,20,30,40,50)],
                         ["startup","warmup","measurement","recovery","drain","teardown"])
    def test_report_handles_missing_endpoint(self):
        async def check(path):
            async with async_playwright() as pw:
                browser=await pw.chromium.launch(executable_path=os.environ.get("MATCHED_CHROMIUM_EXECUTABLE") or None)
                page=await browser.new_page();errors=[]
                page.on("pageerror",lambda e:errors.append(str(e)))
                await page.goto(path.as_uri())
                self.assertIn("unavailable",await page.locator("#clockWarning").inner_text())
                self.assertIn("INCOMPLETE",await page.locator("#rows").inner_text())
                self.assertFalse(errors,errors)
                await browser.close()
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)
            atomic_json(p/"summary.json",dict(results=[dict(stack="python-ws",profile="peak",sessions=30,poll_ms=100,seed=42,
                fixture_sha256="test",browsers=1,measured_seconds=6,offered_per_minute=5000,correct=False,status="incomplete",
                browser_clock_offset_probes=[dict(before=probe())])]))
            asyncio.run(check(write_report(p)))

if __name__=="__main__":unittest.main()
