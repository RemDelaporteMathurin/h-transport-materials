import { expect, test, type Page } from '@playwright/test';

/** Opens a view of the explorer and waits for its records */
async function open(page: Page, view = '') {
  await page.goto(`./${view}`);
  await expect(page.locator('.plot .main-svg').first()).toBeVisible();
}

const heading = (page: Page) => page.getByRole('heading', { name: /^\d+ records?$/ });
const count = async (page: Page) => parseInt((await heading(page).textContent())!);
const column = (page: Page, n: number) => page.locator(`tbody td:nth-child(${n})`).allTextContents();
const address = (page: Page) => page.evaluate(() => location.search + location.hash);
const drawer = (page: Page) => page.getByRole('complementary', { name: 'Record' });
/** what the release and main differ by, so that the tests follow the database */
const differences = async (page: Page) =>
  (await (await page.request.get('../data/dashboard.json')).json()).dev as Record<
    'added' | 'changed' | 'removed',
    string[]
  >;

test('every choice is in the address, and the address gives the same view', async ({ page, context }) => {
  await open(page);
  await page.getByRole('button', { name: 'Solubility' }).click();
  await page.getByRole('button', { name: 'D', exact: true }).click();
  await page.getByRole('button', { name: 'Publication year' }).click();
  await page.getByLabel('From').fill('1970');
  await page.getByLabel('to', { exact: true }).fill('2010');
  await page.keyboard.press('Enter');
  await page.keyboard.press('Escape');
  await page.getByRole('button', { name: 'T', exact: true }).last().click();
  await page.getByRole('checkbox', { name: 'Data points' }).uncheck();
  const view =
    '?property=solubility&law=sieverts&material=tungsten,316l_steel&isotope=H,T&year=1970-2010&x=T&points=no';
  await expect.poll(() => address(page)).toBe(view);

  const other = await context.newPage();
  await open(other, view);
  expect(await count(other)).toBe(await count(page));
  expect(await address(other)).toBe(view);
  await expect(other.getByRole('button', { name: 'Published 1970–2010' })).toBeVisible();
  await expect(other.getByRole('checkbox', { name: 'Data points' })).not.toBeChecked();
});

test('the publication years limit the records', async ({ page }) => {
  await open(page, '?property=diffusivity');
  const all = await count(page);
  await page.getByRole('button', { name: 'Publication year' }).click();
  await page.getByLabel('From').fill('2000');
  await page.keyboard.press('Enter');
  await expect.poll(() => count(page)).toBeLessThan(all);
  for (const source of await column(page, 1)) expect(Number(source.match(/\b(\d{4})\b/)![1])).toBeGreaterThanOrEqual(2000);
  await page.getByLabel('to', { exact: true }).fill('1990');
  await page.keyboard.press('Enter');
  await expect(page.getByRole('alert')).toHaveText('The first year is after the last one.');
  await page.getByRole('button', { name: 'Any year' }).click();
  await expect.poll(() => count(page)).toBe(all);
});

test('the status limits the records, and one status stays on', async ({ page }) => {
  await open(page, '?property=diffusivity');
  await page.getByRole('button', { name: 'Status' }).click();
  await page.getByRole('checkbox', { name: /^Draft/ }).uncheck();
  await expect.poll(() => address(page)).toBe('?property=diffusivity&status=verified,disputed');
  await page.getByRole('checkbox', { name: /^Verified/ }).uncheck();
  await page.getByRole('checkbox', { name: /^Disputed/ }).click();
  await expect(page.getByRole('checkbox', { name: /^Disputed/ })).toBeChecked();
  await expect.poll(() => address(page)).toBe('?property=diffusivity&status=disputed');
});

test('the links of the current explorer work', async ({ page }) => {
  await open(page, '#htm:W-D-H-frauenfelder1969');
  await expect(drawer(page)).toContainText('htm:W-D-H-frauenfelder1969');
  expect(new Set(await column(page, 2))).toEqual(new Set(['Tungsten']));
  await open(page, '?status=disputed');
  await expect.poll(() => address(page)).toBe('?property=diffusivity&status=disputed');
  await open(page, '?db=main');
  await expect(page.getByText('Not released.')).toBeVisible();
});

test('a link followed inside the page changes the view', async ({ page }) => {
  await open(page, '?property=permeability');
  await page.evaluate(() => (location.hash = '#htm:W-D-H-frauenfelder1969'));
  await expect(drawer(page)).toContainText('htm:W-D-H-frauenfelder1969');
  await expect(page.getByRole('button', { name: 'Diffusivity' })).toHaveAttribute('aria-pressed', 'true');
});

test('a view without any record offers a way out', async ({ page }) => {
  await open(page, '?property=diffusivity&material=tungsten&year=1801');
  await expect(heading(page)).toHaveText('0 records');
  await page.getByRole('button', { name: 'Show every diffusivity record' }).click();
  await expect.poll(() => count(page)).toBeGreaterThan(100);
});

test('a record that does not exist is said to be missing', async ({ page }) => {
  await open(page, '#htm:nothing');
  await expect(page.getByRole('status')).toContainText('There is no record htm:nothing');
});

test('the main branch can be shown, with what it changes', async ({ page }) => {
  const { added, changed } = await differences(page);
  // CI makes a release that differs (scripts/test_release.py)
  test.skip(!process.env.CI && !(added.length && changed.length), 'main has no added and changed record');
  await open(page, `#${added[0]}`);
  await page.getByRole('status').getByRole('button', { name: 'Show main' }).click();
  await expect(drawer(page)).toContainText('not released yet');
  await expect(drawer(page).getByRole('link', { name: 'Record page' })).toBeHidden();
  await expect(page.locator('tbody').getByText('not released').first()).toBeVisible();

  await open(page, `?db=main#${changed[0]}`);
  await drawer(page).getByRole('button', { name: 'Show the released record' }).click();
  await expect(drawer(page)).toContainText('The change is not released yet.');
  await expect.poll(() => address(page)).not.toContain('db=main');
});

test('a record that main no longer has is tagged', async ({ page }) => {
  const { removed } = await differences(page);
  test.skip(!process.env.CI && !removed.length, 'main has lost no record');
  await open(page, `#${removed[0]}`);
  await expect(drawer(page)).toContainText('no longer on main');
  await expect(page.locator('tbody').getByText('removed on main').first()).toBeVisible();
});

test('a site without a release says that it is a development build', async ({ page }) => {
  await page.route('**/data/dashboard.json', async (route) => {
    const response = await route.fetch();
    await route.fulfill({ response, json: { ...(await response.json()), dev: null } });
  });
  await open(page, '?property=diffusivity&db=main');
  await expect(page.getByText('Development build')).toBeVisible();
  await expect.poll(() => address(page)).toBe('?property=diffusivity');
});

test('a failure to load the main branch is said, and the release stays', async ({ page }) => {
  await page.route('**/data/dev/htm-data.json', (route) => route.abort());
  await open(page, '?property=diffusivity&db=main');
  await expect(page.getByRole('alert')).toContainText('could not be loaded');
  expect(await count(page)).toBeGreaterThan(100);
});

test('the next visit starts from the last choices, without the filters that hide records', async ({ page }) => {
  await open(page, '?property=permeability&material=copper&year=1980-');
  await page.goto('about:blank');
  await open(page);
  await expect.poll(() => address(page)).toBe('?property=permeability&law=sieverts&material=copper');
});
