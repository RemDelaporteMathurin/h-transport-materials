import { expect, test } from '@playwright/test';

test('the help page is in the header of every page and can be read without scripts', async ({ browser }) => {
  const context = await browser.newContext({ javaScriptEnabled: false });
  const page = await context.newPage();
  for (const from of ['./', './records/W-D-H-frauenfelder1969/']) {
    await page.goto(from);
    await page.getByRole('navigation', { name: 'Site' }).getByRole('link', { name: 'Help' }).click();
    await expect(page.getByRole('heading', { level: 1 })).toHaveText('Help');
  }
  await expect(page.getByRole('heading', { name: 'What is a record?' })).toBeVisible();
  const data = page.getByRole('link', { name: 'htm-data.json' });
  const address = await data.evaluate((a: HTMLAnchorElement) => a.href);
  expect((await page.request.get(address)).status()).toBe(200);
  await context.close();
});

test('the explorer leads to the answer about what it shows', async ({ page }) => {
  await page.goto('./?property=solubility&material=tungsten&mean=yes');
  for (const [about, id] of [
    ['Sieverts or Henry', 'laws'],
    ['a release or main', 'main'],
    ['what the mean shows', 'mean']
  ]) {
    await page.getByRole('link', { name: `Help: ${about}` }).click();
    await expect(page).toHaveURL(new RegExp(`/help/#${id}$`));
    await expect(page.locator(`#${id}`)).toBeInViewport();
    await page.goBack();
    await expect(page.getByRole('button', { name: 'Solubility' })).toHaveAttribute('aria-pressed', 'true');
  }
});

test('what a help link is about shows on keyboard focus', async ({ page }) => {
  await page.goto('./?property=solubility&material=tungsten');
  const link = page.getByRole('link', { name: 'Help: Sieverts or Henry' });
  await link.focus();
  await expect(page.getByRole('tooltip')).toHaveText('Help: Sieverts or Henry');
  await page.keyboard.press('Escape');
  await expect(page.getByRole('tooltip')).toBeHidden();
  await expect(link).toBeFocused();
});
