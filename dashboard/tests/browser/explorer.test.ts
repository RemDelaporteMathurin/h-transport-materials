import { expect, test, type Page } from '@playwright/test';

/** Opens the explorer and fails the test on any error of the page */
async function open(page: Page) {
  const problems: string[] = [];
  page.on('pageerror', (e) => problems.push(e.message));
  page.on('console', (m) => m.type() === 'error' && problems.push(m.text()));
  page.on('requestfailed', (r) => problems.push(`${r.url()}: ${r.failure()?.errorText}`));
  await page.goto('./');
  await expect(page.locator('.plot .main-svg').first()).toBeVisible();
  expect(problems).toEqual([]);
}

const rows = (page: Page) => page.locator('tbody tr');

test('everything comes from the site itself', async ({ page }) => {
  const hosts = new Set<string>();
  page.on('request', (r) => hosts.add(new URL(r.url()).host));
  await open(page);
  expect([...hosts]).toEqual(['localhost:4173']);
  await expect(page.locator('meta[name=robots]')).toHaveAttribute('content', 'noindex');
});

test('the links to the rest of the site answer', async ({ page, request }) => {
  await open(page);
  for (const name of ['Go to the current one', 'Database as JSON', 'Schema']) {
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
  await page.getByRole('checkbox', { name: /^Copper/ }).check();
  await page.keyboard.press('Escape');
  await expect(page.getByRole('checkbox', { name: /^Copper/ })).toBeHidden();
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
      const plot = (await page.locator('.plot .main-svg').first().boundingBox())!;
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
  for (const name of ['Liquid metals', 'Ceramics and carbon']) {
    await page.getByRole('button', { name }).click();
    const box = await page.locator('.panel').boundingBox();
    expect(box && box.x >= 0 && box.x + box.width <= width, name).toBe(true);
    await page.keyboard.press('Escape'); // the open menu covers the next one
  }
});
