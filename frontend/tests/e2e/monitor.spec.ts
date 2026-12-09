import { expect, test } from '@playwright/test';

test('dashboard, pinned order grid, drill-down and alert navigation', async ({page}) => {
  await page.goto('/');
  await expect(page.getByRole('heading', {name:/Algo Monitoring/})).toBeVisible();
  await expect(page.getByRole('heading', {name:'Order coverage overview'})).toBeVisible();
  await page.getByRole('link', {name:'Orders', exact:true}).click();
  await page.getByRole('textbox', {name:'Search orders'}).fill('T-1000');
  await expect(page.getByText('1 of 24 orders')).toBeVisible();
  await page.getByRole('gridcell', {name:'T-1000',exact:true}).dblclick();
  await expect(page.getByRole('dialog')).toBeVisible();
  await expect(page.getByRole('heading', {name:'T-1000 · DEMO-A'})).toBeVisible();
  await page.getByRole('button',{name:'Schedule',exact:true}).click();
  await expect(page.getByRole('dialog').getByRole('button',{name:'Schedule',exact:true})).toHaveAttribute('aria-pressed','true');
  await expect(page.getByRole('dialog').getByText('Per-point quantity',{exact:true})).toBeVisible();
  await expect(page.getByRole('dialog').getByText('T-1000-S0',{exact:true})).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(page.getByRole('dialog')).not.toBeVisible();
  await page.getByRole('link',{name:/Alerts/}).click();
  await expect(page.getByRole('heading',{name:'Alerts',exact:true})).toBeVisible();
});

test('enrichment and simulated updates', async ({page}) => {
  await page.goto('/');
  await page.getByLabel('Data coverage').selectOption('enriched');
  await expect(page.getByText('Enriched fictional feeds', {exact:false})).toBeVisible();
  await page.getByRole('button',{name:'Next demo event'}).click();
  await expect(page.getByText('12:02:00 UTC',{exact:false})).toBeVisible();
  await page.getByRole('button',{name:'Dark mode'}).click();
  await expect(page.getByRole('button',{name:'Light mode'})).toBeVisible();
});

test('alerts show an explicit recovery reason', async ({page}) => {
  await page.goto('/alerts');
  await expect(page.getByRole('heading', {name:'Alerts',exact:true})).toBeVisible();
  await page.getByRole('spinbutton', {name:'Release tolerance'}).fill('100');
  await page.getByRole('combobox', {name:'Alert state'}).selectOption('Cleared');
  await expect(page.getByText('Recovered', {exact:true}).first()).toBeVisible();
});
