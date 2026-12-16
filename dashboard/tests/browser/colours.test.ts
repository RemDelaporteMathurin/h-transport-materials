import { expect, test, type Page } from '@playwright/test';

async function open(page: Page, view = '') {
  await page.goto(`./${view}`);
  await expect(page.locator('.plot .main-svg').first()).toBeVisible();
}
const legend = (page: Page) => page.getByRole('list', { name: 'Colours' }).getByRole('listitem');
const swatches = (page: Page) =>
  page.locator('tbody .swatch').evaluateAll((all) => all.map((s) => getComputedStyle(s).backgroundColor));
const drawer = (page: Page) => page.getByRole('complementary', { name: 'Record' });

test('colour can mean something else than the material', async ({ page }) => {
  await open(page, '?property=diffusivity&material=tungsten');
  await expect(legend(page)).toHaveCount(0);
  expect(new Set(await swatches(page)).size).toBe(1);
  await page.getByLabel('Colour by').selectOption('First author');
  await expect(legend(page)).toHaveCount(9); // eight authors and the others
  expect(new Set(await swatches(page)).size).toBe(9);
  await expect.poll(() => page.evaluate(() => location.search)).toContain('colour=author');
  await page.reload();
  await expect(page.getByLabel('Colour by')).toHaveValue('author');
});

for (const colour of ['isotope', 'year', 'status', 'method']) {
  test(`colour by ${colour}: the legend covers every record`, async ({ page }) => {
    await open(page, `?property=diffusivity&colour=${colour}`);
    const n = (await legend(page).locator('.quiet').allTextContents()).map(Number);
    expect(n.reduce((a, b) => a + b, 0)).toBe(await page.locator('tbody tr').count());
  });
}

test('the mean is drawn and given', async ({ page }) => {
  await open(page, '?property=diffusivity&material=tungsten');
  const curves = page.locator('.plot .scatterlayer .trace');
  const before = await curves.count();
  await page.getByRole('checkbox', { name: 'Mean' }).check();
  await expect(curves).toHaveCount(before + 1);
  await expect(page.locator('.key')).toContainText(/mean law of \d+ records, over all their temperatures: .+ m²\/s, [\d.]+ eV/);
});

test('the record panel gives what is printed, the choices of HTM and the forms', async ({ page }) => {
  await open(page, '#htm:Fe-D-H-addach2005');
  await expect(drawer(page)).toContainText('from Table 2');
  await expect(drawer(page)).toContainText("HTM's fit of the points; the two differ by up to");
  await expect(drawer(page)).toContainText('Open questions');
  await expect(drawer(page)).toContainText('htm.get("htm:Fe-D-H-addach2005")');
  const change = drawer(page).getByRole('link', { name: 'Propose a change' });
  await expect(change).toHaveAttribute('href', /change-record\.yml.*record=htm%3AFe-D-H-addach2005/);
});

test('a computed record leads to the records it comes from', async ({ page }) => {
  const db = await (await page.request.get('../htm-data.json')).json();
  type Derived = { id: string; reported: { form: string; factors: { record: string }[] } };
  const derived = (db.records as Derived[]).find((r) => r.reported.form === 'derived')!;
  await open(page, `#${derived.id}`);
  const input = derived.reported.factors[0]!.record;
  await drawer(page).getByRole('link', { name: input }).click();
  await expect(drawer(page).locator('code').first()).toHaveText(input);
});
