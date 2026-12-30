import { expect, test, type Page } from '@playwright/test';
import { readFileSync } from 'node:fs';

/** Opens the explorer and fails the test on any error of the page */
async function open(page: Page) {
  const problems: string[] = [];
  page.on('pageerror', (e) => problems.push(e.message));
  page.on('console', (m) => m.type() === 'error' && problems.push(m.text()));
  page.on('requestfailed', (r) => problems.push(`${r.url()}: ${r.failure()?.errorText}`));
  await page.goto('./');
  await expect(page.locator('.plot svg').first()).toBeVisible();
  expect(problems).toEqual([]);
}

const rows = (page: Page) => page.locator('tbody tr');

test('everything comes from the site itself', async ({ page, baseURL }) => {
  const hosts = new Set<string>();
  page.on('request', (r) => hosts.add(new URL(r.url()).host));
  await open(page);
  expect([...hosts]).toEqual([new URL(baseURL!).host]);
});

test('the links to the rest of the site answer', async ({ page, request }) => {
  await open(page);
  for (const name of ['Database as JSON', 'Schema']) {
    const address = await page.getByRole('link', { name }).evaluate((a: HTMLAnchorElement) => a.href);
    expect((await request.get(address)).status(), address).toBe(200);
  }
  await expect(page.getByRole('link', { name: 'Documentation' })).toHaveAttribute('href', /\/docs\/$/);
});

test('choosing a property and materials changes the records shown', async ({ page }) => {
  await open(page);
  await expect(page.getByRole('heading', { name: /^\d+ records$/ })).toBeVisible();
  await page.getByRole('button', { name: 'Solubility' }).click();
  await expect(page.getByRole('button', { name: 'Sieverts' })).toHaveAttribute('aria-pressed', 'true');
  await page.getByRole('button', { name: 'Clear all' }).click();
  await page.getByRole('button', { name: 'Pure metals' }).click();
  const copper = page.getByRole('menuitemcheckbox', { name: /^Copper/ });
  await copper.click();
  await expect(copper).toHaveAttribute('aria-checked', 'true'); // the menu stays open
  await page.keyboard.press('Escape');
  await expect(copper).toBeHidden();
  expect(new Set(await page.locator('tbody td:nth-child(2)').allTextContents())).toEqual(new Set(['Copper']));
});

test('a material menu works with the keyboard', async ({ page }) => {
  await open(page);
  await page.getByRole('button', { name: 'Clear all' }).click();
  const trigger = page.getByRole('button', { name: 'Pure metals' });
  await trigger.focus();
  await page.keyboard.press('Enter');
  await expect(page.getByRole('menu')).toBeVisible();
  await page.keyboard.type('Cop');
  await expect(page.getByRole('menuitemcheckbox', { name: /^Copper/ })).toBeFocused();
  await page.keyboard.press('Space');
  await expect(page.getByRole('menuitemcheckbox', { name: /^Copper/ })).toHaveAttribute('aria-checked', 'true');
  await page.keyboard.press('Escape');
  await expect(page.getByRole('menu')).toBeHidden();
  await expect(trigger).toBeFocused();
  await expect(trigger).toContainText('1');
  expect(new Set(await page.locator('tbody td:nth-child(2)').allTextContents())).toEqual(new Set(['Copper']));
});

test('a record opens and closes with the keyboard', async ({ page }) => {
  await open(page);
  const button = page.getByRole('button', { name: 'Frauenfelder 1969' });
  await button.focus();
  await page.keyboard.press('Enter');
  const drawer = page.getByRole('complementary', { name: 'Record' });
  await expect(drawer).toContainText('htm:W-D-H-frauenfelder1969');
  await expect(drawer).toContainText('9000 cal/mol'); // as the paper prints it
  await page.keyboard.press('Escape');
  await expect(drawer).toBeHidden();
});

test('the plot stays in view when a record far down the table is chosen', async ({ page }) => {
  await open(page);
  await rows(page).last().click();
  await expect(page.getByRole('complementary', { name: 'Record' })).toBeVisible();
  await expect(page.locator('.plot')).toBeInViewport();
});

test('the plot makes room for the record', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await open(page);
  await rows(page).first().click();
  const drawer = page.getByRole('complementary', { name: 'Record' });
  await expect(drawer).toBeVisible();
  const left = (await drawer.boundingBox())!.x;
  await expect
    .poll(async () => {
      const plot = (await page.locator('.plot svg').first().boundingBox())!;
      return plot.x + plot.width;
    })
    .toBeLessThanOrEqual(left);
});

test('the theme chosen is kept', async ({ page }) => {
  await open(page);
  await page.getByRole('button', { name: 'Dark mode' }).click();
  await page.reload();
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
  await expect(page.getByRole('button', { name: 'Light mode' })).toBeVisible();
});

test('nothing overflows on a phone', async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 740 });
  await open(page);
  const { scroll, width } = await page.evaluate(() => ({
    scroll: document.documentElement.scrollWidth,
    width: document.documentElement.clientWidth
  }));
  expect(scroll).toBe(width);
  await expect(rows(page).first()).toBeVisible();
  for (const name of ['Liquid metals', 'Ceramics and non-metals']) {
    await page.getByRole('button', { name }).click();
    const box = await page.locator('.menu-panel').boundingBox();
    expect(box && box.x >= 0 && box.x + box.width <= width, name).toBe(true);
    await page.keyboard.press('Escape'); // the open menu covers the next one
  }
});

test('the years panel takes the focus and gives it back', async ({ page }) => {
  await open(page);
  const trigger = page.getByRole('button', { name: 'Publication year' });
  await trigger.click();
  await expect(page.getByLabel('From')).toBeFocused();
  await page.keyboard.type('1990');
  await page.keyboard.press('Enter');
  await page.keyboard.press('Escape');
  await expect(page.getByLabel('From')).toBeHidden();
  const button = page.getByRole('button', { name: 'Published from 1990' });
  await expect(button).toBeFocused();
  const sources = await page.locator('tbody td:nth-child(1)').allTextContents();
  expect(sources.length).toBeGreaterThan(0);
  for (const s of sources) expect(Number(s.match(/\d{4}/)![0]), s).toBeGreaterThanOrEqual(1990);
});

test('the records shown can be downloaded as JSON or CSV', async ({ page }) => {
  await page.goto('./?property=diffusivity&material=tungsten&isotope=H');
  const n = parseInt((await page.getByRole('heading', { name: /^\d+ records$/ }).textContent())!);
  const download = async (format: string) => {
    await page.getByRole('button', { name: 'Download these records' }).click();
    const [file] = await Promise.all([page.waitForEvent('download'), page.getByRole('menuitem', { name: new RegExp(`^${format}`) }).click()]);
    return { name: file.suggestedFilename(), text: readFileSync((await file.path())!, 'utf-8') };
  };
  const json = await download('JSON');
  expect(json.name).toMatch(/^htm-diffusivity-tungsten-[\w.]+\.json$/);
  const db = JSON.parse(json.text);
  expect(db.records).toHaveLength(n);
  expect(db.selection.view).toContain('material=tungsten');
  const csv = await download('CSV');
  expect(csv.name).toMatch(/\.csv$/);
  expect(csv.text.split('\r\n').filter((l) => l && !l.startsWith('#'))).toHaveLength(n + 1);
});
