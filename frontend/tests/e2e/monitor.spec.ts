import { expect, test } from '@playwright/test';

test('unavailable backend never falls back to locally generated data', async ({page}) => {
  await page.route('**/hubs/monitoring/negotiate**', route => route.fulfill({status: 503, body: 'Unavailable'}));
  await page.goto('/');
  await expect(page.getByRole('heading', {name:'Algo Monitoring', exact:true})).toBeVisible();
  await expect(page.getByRole('heading', {name:'Waiting for monitoring data'})).toBeVisible();
  await expect(page.getByText('Live source', {exact:false})).toHaveCount(0);
  await expect(page.getByRole('heading', {name:'Order coverage overview'})).toHaveCount(0);
  await expect(page.getByRole('button', {name:'Next demo event'})).toHaveCount(0);
  await expect(page.getByLabel('Data coverage')).toHaveCount(0);
  await page.getByRole('link', {name:'Orders', exact:true}).click();
  await expect(page.getByRole('heading', {name:'Waiting for monitoring data'})).toBeVisible();
  await expect(page.getByRole('grid')).toHaveCount(0);
  await page.getByRole('link', {name:/Alerts/}).click();
  await expect(page.getByText('No matching alerts')).toHaveCount(0);
  await expect(page.getByRole('heading', {name:'Waiting for monitoring data'})).toBeVisible();
  await page.getByRole('button', {name:'Dark mode'}).click();
  await expect(page.getByRole('button', {name:'Light mode'})).toBeVisible();
});
