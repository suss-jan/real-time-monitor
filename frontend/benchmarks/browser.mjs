// One real Chromium browser, sampling first visible parent rows in the live AG Grid.
import { chromium } from '@playwright/test';
import process from 'node:process';
import { writeFile } from 'node:fs/promises';

const [output, samplesArg] = process.argv.slice(2);
const browser = await chromium.launch({headless:true});
const samples = [];
try {
  const page = await browser.newPage({viewport:{width:1440,height:900}});
  await page.goto('http://127.0.0.1:5173/orders');
  await page.getByText('Live source',{exact:false}).waitFor({timeout:15000});
  for (let i = 0; i < Number(samplesArg); i++) {
    // Target IDs are consecutive in this independent simulator. Pick a future arrival
    // so existing snapshot data cannot masquerade as a new row observation.
    const response = await globalThis.fetch('http://127.0.0.1:5080/api/monitoring/snapshot');
    if (!response.ok) throw new Error('Snapshot unavailable');
    const snapshot = await response.json();
    const latest = Math.max(-1,...snapshot.orders.map(r => Number(r.targetId.split('-').at(-1))));
    const targetId = 'DEMO-T-' + String(latest+6).padStart(6,'0');
    await page.getByRole('textbox',{name:'Search orders'}).fill(targetId);
    const handle = await page.waitForFunction(id => {
      const cell = [...globalThis.document.querySelectorAll('.ag-cell[col-id="targetId"]')]
        .find(e => e.textContent.trim() === id && e.getBoundingClientRect().width > 0);
      return cell ? Date.now() : false;
    },targetId,{timeout:15000,polling:'raf'});
    samples.push({targetId,visibleAt:await handle.jsonValue()});
    await handle.dispose();
  }
  await writeFile(output,JSON.stringify(samples));
} finally {
  await browser.close();
}
