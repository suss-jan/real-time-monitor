import asyncio, importlib.util, tempfile, unittest, os
from pathlib import Path
from unittest.mock import AsyncMock
from playwright.async_api import async_playwright
from report import atomic_json,write_report
from run import clock_quality,browser_clock_probe,classify_failure_phases
from harness.clock import BrowserCalibration,host_clock_quality

spec=importlib.util.spec_from_file_location("failure_contract",Path(__file__).parent/"python/failure.py")
failure=importlib.util.module_from_spec(spec);spec.loader.exec_module(failure)
def probe(offset=0,width=1,t=1000):
    return dict(browser_ms=t+offset,host_mid_ms=t,offset_ms=offset,round_trip_ms=width,
                lower_ms=offset-width/2,upper_ms=offset+width/2)

class ClockFailureTests(unittest.TestCase):
    def test_local_calibration_drift_jump_and_coverage(self):
        def clock(a,b,c):
            return dict(before=a,during=[dict(tick=5000,probe=b)],after=c)
        stable=clock(probe(20,t=1000),probe(21,t=6000),probe(22,t=11000))
        self.assertEqual(clock_quality([stable])["status"],"calibrated")
        calibration=BrowserCalibration(stable)
        self.assertAlmostEqual(calibration.to_host(3520.5),3500)
        self.assertIsNone(calibration.to_host(0))
        self.assertEqual(clock_quality([clock(probe(t=1000),probe(32,t=6000),probe(t=11000))])["status"],"unstable")
        self.assertEqual(clock_quality([clock(probe(0,6,t=1000),probe(t=6000),probe(t=11000))])["status"],"unavailable")
        self.assertEqual(clock_quality([clock(probe(t=1000),None,probe(t=30000))])["status"],"insufficient_coverage")
        self.assertEqual(clock_quality([])["status"],"unavailable")

    def test_host_wall_clock_jump(self):
        def point(m,w):return dict(monotonic_ms=m,wall_ms=w,uncertainty_ms=0)
        self.assertEqual(host_clock_quality([point(0,1000),point(100,1100)])["status"],"stable")
        self.assertEqual(host_clock_quality([point(0,1000),point(100,1130)])["status"],"unstable")
        self.assertEqual(host_clock_quality([point(0,1000)])["status"],"unavailable")

    def test_calibrated_latency_keeps_t4_unchanged(self):
        from harness.metrics import summarize
        clock=dict(before=probe(50,t=1000),during=[dict(tick=100,probe=probe(50,t=2000))],after=probe(50,t=3000))
        c=dict(initialTick=0,gaps=0,duplicates=0,error=None,events=[dict(
            revision=1,tick=100,at=1555,readAt=1502,readyAt=1504,children=["x"],alerts=[],rows=[])],
            renders=[dict(revision=1,committed=1580,visible=[])])
        r=summarize(c,{"x":(1499,1500,1500)},{100:1500},{0:set(),100:set()},{0:{},100:{}},
                    0,1000,True,1400,2400,calibration=BrowserCalibration(clock))
        self.assertEqual(r["source_commit_to_mapped_ms"]["p50"],2)
        self.assertEqual(r["delta_ready_to_received_ms"]["p50"],1)
        self.assertEqual(r["received_to_visible_dom_ms"]["p50"],25)
        self.assertEqual(r["source_commit_to_visible_dom_ms"]["p50"],30)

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
                self.assertIn("unavailable",(await page.locator("#clockWarning").inner_text()).lower())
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
