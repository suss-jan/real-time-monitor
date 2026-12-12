"""Browser smoke check for generated offline report."""
import sys,asyncio,os
from pathlib import Path
from playwright.async_api import async_playwright
# Verify the generated smoke report and real browser rendering evidence.
async def main(path):
    async with async_playwright() as pw:
        browser=await pw.chromium.launch(executable_path=os.environ.get("MATCHED_CHROMIUM_EXECUTABLE") or None)
        page=await browser.new_page(viewport={"width":1440,"height":1000})
        errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
        await page.goto(Path(path).resolve().as_uri())
        assert await page.locator("#rows tr").count()==3
        assert await page.locator("#charts .chart").count()>=10
        assert "complete matched" in await page.locator("#coverage").inner_text()
        if await page.locator("#profile").input_value()=="market_open":
            assert await page.locator("#openingRows tr").count()==3
            assert await page.locator("#marketCharts .chart").count()==10
            assert "additional opening work orders" in await page.locator("#marketDescription").inner_text()
            # A failed calibration must not hide a valid individual trial trace.
            await page.evaluate("""() => {
              const rows=state.summary.results;
              rows.forEach(r=>{r.clock_quality={host_status:"stable",status:r.stack==="dotnet-signalr"?"calibrated":"unstable"};r.worst_lightweight_t3={p95:3};});
              render();
            }""")
            assert "Comparison excluded" in await page.locator("#charts").inner_text()
            assert "3.000 ms" in await page.locator("#charts .chart").filter(has=page.get_by_role("heading",name="Lightweight publication (T3) — P95",exact=True)).inner_text()
            assert "Excluded: browser calibration unstable" in await page.locator("#openingRows").inner_text()
            assert await page.locator("#marketCharts .chart").filter(has=page.get_by_role("heading",name="End-to-end P95",exact=True)).locator("svg").count()==1
            await page.evaluate('state=JSON.parse(document.getElementById("data").textContent);render()')
        else:
            assert await page.locator("#parityRows tr").count()==4
        assert await page.locator("#clockWarning").count()==1
        await page.locator("#percentile").select_option("p99")
        assert "T2 P99" in (await page.locator("#head").inner_text()).upper()
        await page.locator("#percentile").select_option("p95")
        # Responsive comparison layout and full-width horizontal bar tracks.
        for width,columns in ((1440,3),(900,2),(390,1)):
            await page.set_viewport_size({"width":width,"height":1000})
            actual=await page.locator("#charts").evaluate("e => getComputedStyle(e).gridTemplateColumns.split(/\\s+/).length")
            assert actual==columns,(width,actual,columns)
            track=await page.locator("#charts .track").first.evaluate("e => e.getBoundingClientRect().width/e.parentElement.getBoundingClientRect().width")
            assert track>=0.98,(width,track)
        await page.set_viewport_size({"width":1440,"height":1000})
        assert not errors,errors
        if "--screenshot" in sys.argv:
            await page.screenshot(path=str(Path(path).with_name("report-preview.png")),full_page=True)
        await browser.close()
if __name__=="__main__":asyncio.run(main(sys.argv[1]))
