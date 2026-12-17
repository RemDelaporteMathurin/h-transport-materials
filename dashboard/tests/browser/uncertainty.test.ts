import { expect, test } from '@playwright/test';

test('the spread is drawn, explained and in the address', async ({ page }) => {
  await page.goto('./?property=diffusivity&material=tungsten');
  await page.getByRole('checkbox', { name: 'Spread' }).check();
  await expect(page).toHaveURL(/&spread=yes/);
  await expect(page.locator('.key')).toContainText('spread of the records that cover each temperature');
  await expect(page.locator('.plot .fills path').first()).toBeAttached();
  await page.getByRole('checkbox', { name: 'Spread' }).uncheck();
  await expect(page.locator('.plot .fills path')).toHaveCount(0);
});

test('a selection too small for a spread says so', async ({ page }) => {
  await page.goto('./?property=diffusivity&material=tungsten&year=1969&spread=yes');
  await expect(page.locator('.key')).toContainText('fewer than three records');
});

// the latest release may be older than the uncertainties: main always has them
test('the band of a fit shows with the record that is open', async ({ page, request }) => {
  const site = await (await request.get('data/dashboard.json')).json();
  await page.goto(`./?property=solubility&material=lipb${site.dev ? '&db=main' : ''}`);
  await expect(page.locator('.plot .main-svg').first()).toBeVisible();
  await expect(page.locator('.plot .fills path')).toHaveCount(0);
  await page.getByRole('button', { name: 'Reiter 1991' }).first().click();
  await expect(page.locator('.key')).toContainText("95% band of HTM's fit, Reiter 1991");
  await expect(page.locator('.plot .fills path')).toHaveCount(1);
  await expect(page.getByRole('complementary', { name: 'Record' })).toContainText(/within a factor [\d.]+ over the range/);
});

test('a printed uncertainty is given with its meaning', async ({ page, request }) => {
  const site = await (await request.get('data/dashboard.json')).json();
  await page.goto(`./?property=solubility&material=lipb${site.dev ? '&db=main' : ''}#htm:LiPb-S-H-fauvet1988`);
  const drawer = page.getByRole('complementary', { name: 'Record' });
  await expect(drawer).toContainText('± 2 × 10⁻⁹ atfr / Pa⁰·⁵ (the paper does not say of what kind)');
});
