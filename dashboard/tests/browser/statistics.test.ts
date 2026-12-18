import { expect, test, type Page } from '@playwright/test';

/** Opens a view of the statistics page and waits for the database */
async function open(page: Page, view = '') {
  await page.goto(`./statistics/${view}`);
  await expect(page.getByRole('group', { name: 'Property' })).toBeVisible();
  await expect(page.locator('.chart svg path').first()).toBeVisible();
}

const card = async (page: Page, name: string) =>
  Number(await page.locator('.cards div', { has: page.getByText(name, { exact: true }) }).locator('dd').textContent());
const address = (page: Page) => page.evaluate(() => location.search);
const database = async (page: Page) =>
  (await (await page.request.get('htm-data.json')).json()) as { records: { material: string; isotope: string }[] };

test('the statistics page is in the header of every page and reads without scripts', async ({ browser }) => {
  const context = await browser.newContext({ javaScriptEnabled: false });
  const page = await context.newPage();
  for (const from of ['./', './help/', './records/W-D-H-frauenfelder1969/']) {
    await page.goto(from);
    await page.getByRole('navigation', { name: 'Site' }).getByRole('link', { name: 'Statistics' }).click();
    await expect(page.getByRole('heading', { level: 1 })).toHaveText('Statistics');
  }
  const { records } = await database(page);
  expect(await card(page, 'Records')).toBe(records.length);
  // the numbers of the charts are tables, open without a script
  await expect(page.getByRole('table').first()).toBeVisible();
  await expect(page.getByRole('rowheader', { name: 'Journal of Nuclear Materials' })).toBeVisible();
  await context.close();
});

test('a selection counts its records and splits the papers by material', async ({ page }) => {
  await open(page);
  const { records } = await database(page);
  expect(await card(page, 'Records')).toBe(records.length);

  await open(page, '?material=tungsten,nickel&isotope=T&split=material');
  const chosen = records.filter((r) => ['tungsten', 'nickel'].includes(r.material) && r.isotope === 'T');
  expect(await card(page, 'Records')).toBe(chosen.length);
  const years = page.locator('section', { has: page.getByRole('heading', { name: /^Papers per publication/ }) });
  await expect(years.locator('.legend li')).toHaveText(['Tungsten', 'Nickel']);
  await expect(page.getByRole('button', { name: 'Remove Tungsten' })).toBeVisible();
});

test('every choice is in the address', async ({ page }) => {
  await open(page);
  await page.getByRole('button', { name: /^Diffusivity/ }).click();
  await page.getByRole('button', { name: 'D', exact: true }).click();
  await page.getByRole('button', { name: 'Pure metals' }).click();
  await page.getByRole('menuitemcheckbox', { name: /^Tungsten/ }).click();
  await page.keyboard.press('Escape');
  await page.getByRole('button', { name: 'Decade' }).click();
  await page.getByLabel('Split the papers by').selectOption('isotope');
  const view = '?property=diffusivity&material=tungsten&isotope=H,T&by=decade&split=isotope';
  await expect.poll(() => address(page)).toBe(view);
  await expect(page.getByRole('heading', { name: 'Papers per publication decade' })).toBeVisible();

  await page.getByRole('link', { name: 'Show these records in the explorer' }).click();
  await expect(page).toHaveURL(/\/\?property=diffusivity&material=tungsten&isotope=H,T$/);
  await expect(page.getByRole('heading', { name: /^\d+ records?$/ })).toBeVisible();

  await page.goBack();
  await expect.poll(() => address(page)).toBe(view);
  await page.getByRole('button', { name: 'Count everything' }).click();
  await expect.poll(() => address(page)).toBe('?by=decade&split=isotope');
});

test('the main branch can be counted', async ({ page }) => {
  const dev = (await (await page.request.get('data/dashboard.json')).json()).dev;
  test.skip(!dev, 'the site was built without a release');
  await open(page, '?db=main');
  await expect(page.getByText('The main branch, not released.')).toBeVisible();
  expect(await card(page, 'Records')).toBe(dev.counts.records);
  await page.getByRole('button', { name: /^Release / }).click();
  await expect.poll(() => address(page)).toBe('');
});

test('bars glide to their new length, unless the reader asks for less motion', async ({ page }) => {
  await open(page);
  const years = page.locator('section', { has: page.getByRole('heading', { name: /^Papers per publication/ }) });
  /** the drawings of the bars, sampled while they change */
  const frames = async () => {
    const seen = new Set<string>();
    for (let k = 0; k < 12; k++) {
      seen.add((await years.locator('.chart path').evaluateAll((paths) => paths.map((p) => p.getAttribute('d')).join())) ?? '');
      await page.waitForTimeout(40);
    }
    return seen.size;
  };
  await page.getByRole('button', { name: 'D', exact: true }).click();
  expect(await frames()).toBeGreaterThan(2);

  await page.emulateMedia({ reducedMotion: 'reduce' });
  await page.getByRole('button', { name: 'D', exact: true }).click();
  expect(await frames()).toBeLessThanOrEqual(2);
});

test('the whole band of a category answers the pointer', async ({ page }) => {
  await open(page, '?material=tungsten,nickel&split=material&by=decade');
  const years = page.locator('section', { has: page.getByRole('heading', { name: /^Papers per publication/ }) });
  const plot = years.locator('.chart rect.catch');
  await plot.scrollIntoViewIfNeeded();
  const box = (await plot.boundingBox())!;
  // high above the bars, in the band of the 2010s
  await page.mouse.move(box.x + box.width * 0.82, box.y + 4);
  await expect(years.locator('.tip')).toContainText('2010s');
  await expect(years.locator('.tip')).toContainText(/Tungsten: \d+ papers/);
});

test('the coverage map counts the records of each material and property, and opens them', async ({ page }) => {
  await open(page);
  const { records } = await database(page);
  const map = page.locator('section', { has: page.getByRole('heading', { name: 'Records per material and property' }) });
  const tungsten = map.getByRole('row', { name: /^Tungsten / });
  await expect(tungsten.locator('td.total')).toHaveText(String(records.filter((r) => r.material === 'tungsten').length));

  // one kind of material at a time, the first by default
  const kinds = map.getByRole('combobox', { name: 'Kind of material' });
  await expect(kinds).toHaveValue('Pure metals');
  await expect(map.getByRole('rowheader', { name: '316L steel', exact: true })).toHaveCount(0);
  await kinds.selectOption('Steels');
  await expect(map.getByRole('rowheader', { name: '316L steel', exact: true })).toBeVisible();
  await expect(tungsten).toHaveCount(0);
  await kinds.selectOption('');
  await expect(tungsten).toBeVisible();
  await kinds.selectOption('Pure metals');

  await map.getByRole('button', { name: 'Per property and isotope' }).click();
  await expect.poll(() => address(page)).toBe('?coverage=isotope');
  await expect(map.getByRole('columnheader', { name: 'T', exact: true })).toHaveCount(5);
  const n = records.filter((r) => r.material === 'tungsten' && r.isotope === 'D' && (r as unknown as { property: string }).property === 'diffusivity').length;
  const cell = map.getByRole('link', { name: `Tungsten, Diffusivity, D: ${n} ${n === 1 ? 'record' : 'records'}, in the explorer` });
  await cell.click();
  await expect(page).toHaveURL(/\/\?property=diffusivity.*material=tungsten.*isotope=D/);
  await expect(page.getByRole('row')).toHaveCount(n + 1);
});

test('the coverage map reads without scripts', async ({ browser }) => {
  const context = await browser.newContext({ javaScriptEnabled: false });
  const page = await context.newPage();
  await page.goto('./statistics/');
  // every kind, since the menu needs a script
  await expect(page.getByRole('rowheader', { name: 'Tungsten', exact: true })).toBeVisible();
  await expect(page.getByRole('rowheader', { name: '316L steel', exact: true })).toBeVisible();
  await expect(page.getByRole('combobox', { name: 'Kind of material' })).toHaveCount(0);
  await context.close();
});
