import { expect, test, type Page } from '@playwright/test';

const drawer = (page: Page) => page.getByRole('complementary', { name: 'Record' });

test('every record has a page', async ({ request }) => {
  const db = await (await request.get('../htm-data.json')).json();
  const missing: string[] = [];
  for (const { id } of db.records as { id: string }[]) {
    const response = await request.get(`records/${id.replace('htm:', '')}/`);
    if (response.status() !== 200 || !(await response.text()).includes(`<code>${id}</code>`)) missing.push(id);
  }
  expect(missing).toEqual([]);
});

test('a record page can be read without scripts', async ({ browser }) => {
  const context = await browser.newContext({ javaScriptEnabled: false });
  const page = await context.newPage();
  await page.goto('./records/W-D-H-frauenfelder1969/');
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('Frauenfelder 1969');
  await expect(page.getByText('9000 cal/mol')).toBeVisible();
  await expect(page).toHaveTitle('Diffusivity of hydrogen in Tungsten, Frauenfelder 1969 | H-Transport Materials');
  const data = JSON.parse((await page.locator('script[type="application/ld+json"]').textContent())!);
  expect(data).toMatchObject({
    '@type': 'Dataset',
    identifier: 'htm:W-D-H-frauenfelder1969',
    isBasedOn: 'https://doi.org/10.1116/1.1492699'
  });
  await context.close();
});

test('a record page gives the same JSON as the file of the record', async ({ page, request }) => {
  await page.goto('./records/W-D-H-frauenfelder1969/');
  const [address] = await Promise.all([
    page.getByRole('link', { name: 'Download as JSON' }).evaluate((a: HTMLAnchorElement) => a.href),
    page.getByText('The record as JSON').click()
  ]);
  const shown = JSON.parse((await page.locator('details pre').textContent())!);
  expect(shown).toEqual(await (await request.get(address)).json());
  await expect(page.locator('.plot .main-svg').first()).toBeVisible();
});

test('from the explorer to a record page and back', async ({ page }) => {
  const problems: string[] = [];
  page.on('pageerror', (e) => problems.push(e.message));
  await page.goto('./#htm:W-D-H-frauenfelder1969');
  await drawer(page).getByRole('link', { name: 'Record page' }).click();
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('Frauenfelder 1969');
  await expect(page).toHaveURL(/\/records\/W-D-H-frauenfelder1969\/$/);
  await page.getByRole('link', { name: /^Show it among/ }).click();
  await expect(drawer(page)).toContainText('htm:W-D-H-frauenfelder1969');
  await page.goBack();
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('Frauenfelder 1969');
  expect(problems).toEqual([]);
});

test('a computed record links to the pages of the records it comes from', async ({ page, request }) => {
  const db = await (await request.get('../htm-data.json')).json();
  type Derived = { id: string; reported: { form: string; factors: { record: string }[] } };
  const derived = (db.records as Derived[]).find((r) => r.reported.form === 'derived')!;
  const input = derived.reported.factors[0]!.record;
  await page.goto(`./records/${derived.id.replace('htm:', '')}/`);
  await page.getByRole('link', { name: input }).click();
  await expect(page.getByRole('article').locator('code').first()).toHaveText(input);
});

test('a record page fits on a phone', async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 740 });
  await page.goto('./records/Fe-D-H-addach2005/');
  await expect(page.locator('.plot .main-svg').first()).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(375);
  const details = (await page.locator('.details').boundingBox())!;
  expect(details.x + details.width).toBeLessThanOrEqual(375 - 16);
});
