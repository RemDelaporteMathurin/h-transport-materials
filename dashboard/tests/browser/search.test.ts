import { expect, test, type Page } from '@playwright/test';

const field = (page: Page) => page.getByRole('combobox', { name: 'Search the records' });
const results = (page: Page) => page.getByRole('listbox').getByRole('option');
const drawer = (page: Page) => page.getByRole('complementary', { name: 'Record' });
const count = (page: Page) => page.locator('.results').getByRole('status');

test('a result opens the record, from any page', async ({ page }) => {
  for (const from of ['./help/', './records/Fe-D-H-addach2005/', './?property=permeability&material=copper&year=1980-']) {
    await page.goto(from);
    await field(page).fill('frauenfelder 1969 diffusivity');
    await expect(count(page)).toContainText('1 record in release');
    await results(page).click();
    await expect(drawer(page)).toContainText('htm:W-D-H-frauenfelder1969');
    await expect(page).toHaveURL(/\?property=diffusivity&material=tungsten#htm:W-D-H-frauenfelder1969$/);
    await expect(results(page)).toHaveCount(0);
  }
  await page.goBack();
  await expect(page.getByRole('button', { name: 'Permeability' })).toHaveAttribute('aria-pressed', 'true');
});

test('the search works with the keyboard alone', async ({ page }) => {
  await page.goto('./#htm:W-D-H-frauenfelder1969');
  await expect(drawer(page)).toBeVisible();
  await page.keyboard.press('/');
  await expect(field(page)).toBeFocused();
  await page.keyboard.type('tungsten');
  await expect(results(page)).toHaveCount(20);
  await expect(results(page).first()).toHaveAttribute('data-highlighted'); // what Enter would open
  await page.keyboard.press('ArrowDown');
  await expect(results(page).nth(1)).toHaveAttribute('data-highlighted');
  await expect(results(page).first()).not.toHaveAttribute('data-highlighted');
  await expect(field(page)).toBeFocused();
  const second = await results(page).nth(1).getAttribute('id');
  await expect(field(page)).toHaveAttribute('aria-activedescendant', second!);
  await page.keyboard.press('Escape');
  await expect(results(page)).toHaveCount(0);
  await expect(field(page)).toHaveValue('tungsten');
  await expect(drawer(page)).toBeVisible(); // Escape only closed the results
  await field(page).fill('W-S-H-frauenfelder1969');
  await expect(results(page)).toHaveCount(1);
  await page.keyboard.press('Enter');
  await expect(drawer(page)).toContainText('htm:W-S-H-frauenfelder1969');
});

test('a long list is shown on demand, and no result is said', async ({ page }) => {
  await page.goto('./help/');
  await field(page).fill('tungsten');
  const all = page.getByRole('button', { name: /^Show all \d+ records$/ });
  const n = parseInt((await all.textContent())!.match(/\d+/)![0]);
  await all.click();
  await expect(results(page)).toHaveCount(n);
  await expect(field(page)).toBeFocused();
  await field(page).fill('tungsten zzzz');
  await expect(count(page)).toHaveText(/^No records in release/);
  await page.getByRole('heading', { level: 1 }).click({ position: { x: 5, y: 5 } });
  await expect(count(page)).toBeHidden();
});

test('when main is shown, the search is made in main', async ({ page }) => {
  const { dev } = await (await page.request.get('data/dashboard.json')).json();
  test.skip(!process.env.CI && !dev.added.length, 'main has no added record');
  const id: string = dev.added[0];
  await page.goto('./?property=diffusivity');
  await field(page).fill(id);
  await expect(count(page)).toContainText('in release');
  await expect(results(page).getByText(id, { exact: true })).toHaveCount(0);
  await page.goto('./?property=diffusivity&db=main');
  await expect(page.getByText('Not released.')).toBeVisible();
  await field(page).fill(id);
  await expect(count(page)).toContainText('in main');
  await results(page).first().click();
  await expect(drawer(page)).toContainText(id);
  await expect(page).toHaveURL(/db=main/);
});

test('a failure to load the database is said, and the next try works', async ({ page }) => {
  await page.route('**/htm-data.json', (route) => route.abort());
  await page.goto('./help/');
  await field(page).fill('tungsten');
  await expect(count(page)).toContainText('could not be loaded');
  await page.unroute('**/htm-data.json');
  await field(page).fill('tungsten 1969');
  await expect(results(page).first()).toBeVisible();
});

test('the search fits on a phone', async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 740 });
  await page.goto('./help/');
  await field(page).fill('traps');
  await expect(results(page).first()).toBeVisible();
  const box = (await page.locator('.results').boundingBox())!;
  expect(box.x).toBeGreaterThanOrEqual(0);
  expect(box.x + box.width).toBeLessThanOrEqual(375);
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(375);
});
