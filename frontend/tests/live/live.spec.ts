import { expect, test } from '@playwright/test';

test('real local source delivers snapshot, order detail and changing session clock', async ({page}) => {
  await page.goto('/');
  await expect(page.getByText('Live source', {exact:false})).toBeVisible({timeout: 15000});
  await expect(page.getByRole('heading',{name:'Order coverage overview'})).toBeVisible();
  await expect(page.getByRole('button',{name:'Next demo event'})).toHaveCount(0);
  const clock = page.getByText(/Simulated session ·/);
  const first = await clock.innerText();
  await expect.poll(() => clock.innerText(), {timeout: 15000}).not.toBe(first);
  await page.getByRole('link',{name:'Orders',exact:true}).click();
  await page.getByRole('textbox',{name:'Search orders'}).fill('DEMO-T-000000');
  await expect(page.getByText('1 of 24 orders')).toBeVisible();
  await page.getByRole('gridcell',{name:'DEMO-T-000000',exact:true}).dblclick();
  const dialog = page.getByRole('dialog');
  await expect(dialog.getByRole('heading',{name:'DEMO-T-000000 · FICTION-00'})).toBeVisible();
  await dialog.getByRole('button',{name:'Schedule',exact:true}).click();
  await expect(dialog.getByText('DEMO-T-000000-S0',{exact:true})).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(dialog).not.toBeVisible();
});
