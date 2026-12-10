"""Browser smoke check for generated offline report."""
import sys,asyncio
from pathlib import Path
from playwright.async_api import async_playwright
async def main(path):
    async with async_playwright() as pw:
        browser=await pw.chromium.launch()
        page=await browser.new_page()
        errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
        await page.goto(Path(path).resolve().as_uri())
        assert await page.locator("#rows tr").count()==3
        assert await page.locator("#charts .chart").count()>=10
        assert "complete matched" in await page.locator("#coverage").inner_text()
        assert await page.locator("#parityRows tr").count()==4
        await page.locator("#percentile").select_option("p99")
        assert "T2 P99" in (await page.locator("#head").inner_text()).upper()
        assert not errors,errors
        await page.screenshot(path=str(Path(path).with_name("report-preview.png")),full_page=True)
        await browser.close()
if __name__=="__main__":asyncio.run(main(sys.argv[1]))
