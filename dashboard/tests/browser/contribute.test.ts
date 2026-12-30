import { expect, test, type Page } from '@playwright/test';

/** Crossref, answered here: the tests do not depend on the network */
async function crossref(page: Page, known = true) {
  await page.route('https://api.crossref.org/**', (route) =>
    known
      ? route.fulfill({
          json: {
            message: {
              title: ['Diffusion of hydrogen in tungsten'],
              author: [{ given: 'R.', family: 'Frauenfelder' }],
              issued: { 'date-parts': [[1969]] },
              'container-title': ['Journal of Vacuum Science and Technology']
            }
          }
        })
      : route.fulfill({ status: 404, body: 'Resource not found.' })
  );
}
const next = (page: Page) => page.getByRole('button', { name: 'Next' }).click();

test('the wizard fills the new-record form, step by step', async ({ page }) => {
  await crossref(page);
  await page.goto('./');
  await page.getByRole('link', { name: 'Contribute a record' }).click();
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('Contribute a record');

  // nothing typed: the step says what it needs
  await next(page);
  await expect(page.getByRole('alert')).toContainText('Give the DOI of the paper.');

  await page.getByLabel('DOI').fill('https://doi.org/10.1116/1.1492699');
  await expect(page.getByText('Diffusion of hydrogen in tungsten')).toBeVisible();
  await expect(page.getByText('HTM already has 2 records from this paper')).toBeVisible();
  await page.getByLabel('Where in the paper').fill('Eq. 3');
  await next(page);

  await page.getByLabel('Diffusivity').check();
  await expect(page.getByRole('group', { name: 'Law' })).toHaveCount(0);
  await page.getByLabel('Material').selectOption('tungsten');
  await page.getByLabel('H', { exact: true }).check();
  await next(page);

  await page.getByLabel(/^An Arrhenius law/).check();
  await page.getByLabel('Pre-exponential factor', { exact: true }).fill('4.1e-3');
  await page.getByLabel('Unit of the pre-exponential factor').fill('cm^2/s');
  await page.getByLabel('Activation energy', { exact: true }).fill('9000');
  await page.getByLabel('Unit of the activation energy').fill('cal/mol');
  await page.getByLabel('Lowest temperature').fill('1100');
  await page.getByLabel('Highest temperature').fill('2400');
  // the law typed, over the records HTM has
  await expect(page.locator('.plot .own-fit.given')).toHaveCount(1);
  await expect(page.getByText('As read: 4.10 × 10⁻⁷ m²/s, 0.390 eV.')).toBeVisible();
  await next(page);
  await next(page);

  await expect(page.getByRole('heading', { name: 'Check and send' })).toBeVisible();
  const href = await page.getByRole('link', { name: 'Open the filled form on GitHub' }).getAttribute('href');
  const url = new URL(href!);
  expect(url.pathname).toMatch(/\/issues\/new$/);
  expect(Object.fromEntries(url.searchParams)).toMatchObject({
    template: 'wizard-record.yml',
    title: 'New record: Tungsten diffusivity H (Frauenfelder 1969)',
    doi: '10.1116/1.1492699',
    location: 'Eq. 3',
    property: 'Diffusivity',
    law: 'Not applicable (diffusivity and surface coefficients)',
    material: 'tungsten',
    isotope: 'H',
    pre_exp: '4.1e-3',
    pre_exp_unit: 'cm^2/s',
    act_energy: '9000',
    act_energy_unit: 'cal/mol',
    t_min: '1100',
    t_max: '2400'
  });

  // the draft stays in the tab
  await page.reload();
  await expect(page.getByRole('heading', { name: 'Check and send' })).toBeVisible();
  await page.getByRole('button', { name: 'Start another record' }).click();
  await expect(page.getByLabel('DOI')).toHaveValue('');
});

test('a second record from the same draft opens the values, whatever units the first one left', async ({ page }) => {
  await crossref(page);
  await page.goto('./contribute/');
  await page.getByLabel('DOI').fill('10.1116/1.1492699');
  await next(page);
  await page.getByLabel('Permeability').check();
  await page.getByLabel(/^Sieverts' law/).check();
  await page.getByLabel('Material').selectOption('nickel');
  await page.getByLabel('T', { exact: true }).check();
  await next(page);
  await page.getByLabel(/^Data points and the authors' Arrhenius fit/).check();
  await page.getByLabel('Pre-exponential factor', { exact: true }).fill('7.02e-7');
  await page.getByLabel('Unit of the pre-exponential factor').fill('mol/m/s/Pa^0.5');
  await page.getByLabel('Activation energy', { exact: true }).fill('52.8');
  await page.getByLabel('Unit of the activation energy').fill('kJ/mol');
  await page.getByRole('textbox', { name: 'Data points' }).fill('2.8259, 1.139e-14\n3.0914, 1.85e-15');
  await page.getByLabel('Unit of y').fill('mol/m/s/Pa^0.5');

  // the unit of a permeability, typed twice, is unknown for a diffusivity
  await page.getByRole('button', { name: 'Back' }).click();
  await page.getByLabel('Diffusivity').check();
  await next(page);
  await expect(page.getByRole('heading', { name: 'The values' })).toBeVisible();
  await expect(page.getByText('The preview does not know the unit mol/m/s/Pa^0.5')).toHaveCount(1);
});

test('a volume of gas: the wizard asks for its temperature and pressure', async ({ page }) => {
  await crossref(page);
  await page.goto('./contribute/?property=permeability&law=sieverts&material=nickel&isotope=H&doi=10.1116/1.1492699');
  await next(page);
  await next(page);
  await page.getByLabel(/^An Arrhenius law/).check();
  await page.getByLabel('Pre-exponential factor', { exact: true }).fill('2.6e-9');
  await page.getByLabel('Unit of the pre-exponential factor').fill('mol/m/s/Pa^0.5');
  await page.getByLabel('Activation energy', { exact: true }).fill('62.7');
  await page.getByLabel('Unit of the activation energy').fill('kJ/mol');
  const reference = page.getByLabel('Temperature and pressure of the gas volume');
  await expect(reference).toHaveCount(0);

  await page.getByLabel('Unit of the pre-exponential factor').fill('m³(STP)/m/s/√Pa');
  await expect(page.getByLabel('Density of the material')).toHaveCount(0);
  await next(page);
  await expect(page.getByRole('alert')).toContainText('at which temperature and pressure');
  await reference.selectOption('0 °C and 1 atm');
  await expect(page.getByText(/^As read: 6\.99 × 10¹⁶ .*, 0\.650 eV\.$/)).toBeVisible();
  await expect(page.locator('.plot .own-fit.given')).toHaveCount(1);

  // an atomic fraction needs other things
  await page.getByRole('button', { name: 'Back' }).click();
  await page.getByLabel('Solubility').check();
  await next(page);
  await page.getByLabel('Unit of the pre-exponential factor').fill('at.%/atm^0.5');
  await expect(reference).toHaveCount(0);
  await page.getByLabel('Density of the material').fill('8.9 g/cm^3');
  await page.getByLabel('Where the density and molar mass come from').fill('Table 1');
  await expect(page.getByText(/^As read: /)).toBeVisible();

  await page.getByRole('button', { name: 'Back' }).click();
  await page.getByLabel('Permeability').check();
  await next(page);
  await page.getByLabel('Unit of the pre-exponential factor').fill('m³(STP)/m/s/√Pa');
  await next(page);
  await next(page);
  const href = await page.getByRole('link', { name: 'Open the filled form on GitHub' }).getAttribute('href');
  const sent = Object.fromEntries(new URL(href!).searchParams);
  expect(sent).toMatchObject({ pre_exp_unit: 'm³(STP)/m/s/√Pa', gas_reference: '0 °C and 1 atm' });
  expect(sent).not.toHaveProperty('density');
});

test('a material that HTM does not have is added with its record, and kept for the next one', async ({ page }) => {
  await crossref(page);
  await page.goto('./contribute/?property=diffusivity&isotope=D&doi=10.1116/1.1492699');
  // the title of the issue needs the authors and year from Crossref
  await expect(page.getByText('Diffusion of hydrogen in tungsten')).toBeVisible();
  await next(page);
  await page.getByLabel('Material', { exact: true }).selectOption({ label: 'Not in this list' });
  await next(page);
  await expect(page.getByRole('alert')).toContainText('Give the name of the material.');

  // a name HTM has
  const name = page.getByLabel('Name of the new material');
  await name.fill('Eurofer-97');
  await page.getByRole('button', { name: 'Use EUROFER97' }).click();
  await expect(page.getByLabel('Material', { exact: true })).toHaveValue('eurofer_97');
  await page.getByLabel('Material', { exact: true }).selectOption({ label: 'Not in this list' });

  await name.fill('Erbium oxide');
  await page.getByLabel('Kind of material').selectOption('steel');
  await expect(page.getByLabel('Chemical formula')).toHaveCount(0);
  await page.getByLabel('Kind of material').selectOption('ceramic or compound');
  await page.getByLabel('Chemical formula').fill('Er2O3');
  await expect(page.getByText('htm:Er2O3-')).toBeVisible();
  await next(page);

  await page.getByLabel(/^An Arrhenius law/).check();
  await page.getByLabel('Pre-exponential factor', { exact: true }).fill('4.1e-7');
  await page.getByLabel('Unit of the pre-exponential factor').fill('m^2/s');
  await page.getByLabel('Activation energy', { exact: true }).fill('0.9');
  await page.getByLabel('Unit of the activation energy').fill('eV');
  await expect(page.getByText('HTM has no diffusivity of this material yet')).toBeVisible();
  await expect(page.locator('.plot .own-fit.given')).toHaveCount(1);
  await next(page);
  await next(page);
  const href = await page.getByRole('link', { name: 'Open the filled form on GitHub' }).getAttribute('href');
  const sent = Object.fromEntries(new URL(href!).searchParams);
  expect(sent).toMatchObject({
    title: 'New record: Erbium oxide diffusivity D (Frauenfelder 1969)',
    material: 'not in this list (describe it below)',
    material_name: 'Erbium oxide',
    material_kind: 'ceramic or compound',
    material_formula: 'Er2O3'
  });

  await page.getByRole('button', { name: 'Another record from this paper' }).click();
  await expect(page.getByLabel('DOI')).toHaveValue('10.1116/1.1492699');
  await next(page);
  await expect(name).toHaveValue('Erbium oxide');
  await expect(page.getByLabel('Diffusivity')).not.toBeChecked();
});

test('a DOI that Crossref does not know is said, and does not stop the wizard', async ({ page }) => {
  await crossref(page, false);
  await page.goto('./contribute/');
  await page.getByLabel('DOI').fill('10.9999/not.there');
  await expect(page.getByText('Crossref does not know this DOI')).toBeVisible();
  await next(page);
  await expect(page.getByRole('heading', { name: 'What it measures' })).toBeVisible();
});

test('the explorer, a record and the coverage map open the wizard on what they know', async ({ page }) => {
  await crossref(page);
  await page.goto('./?property=solubility&law=henry&material=tungsten&isotope=D');
  await page.getByRole('link', { name: 'Add a missing paper' }).click();
  await page.getByLabel('DOI').fill('10.1116/1.1492699');
  await next(page);
  await expect(page.getByLabel('Solubility')).toBeChecked();
  await expect(page.getByLabel("Henry's law (pressure)")).toBeChecked();
  await expect(page.getByLabel('Material')).toHaveValue('tungsten');
  await expect(page.getByLabel('D', { exact: true })).toBeChecked();

  await page.goto('./records/W-D-H-frauenfelder1969/');
  await page.getByRole('link', { name: 'Add a record from this paper' }).click();
  await expect(page.getByLabel('DOI')).toHaveValue('10.1116/1.1492699');

  await page.goto('./statistics/?coverage=isotope');
  await page.getByRole('link', { name: 'Tungsten, Dissociation, T: no record. Contribute one' }).click();
  await page.getByLabel('DOI').fill('10.1116/1.1492699');
  await next(page);
  await expect(page.getByLabel('Dissociation coefficient')).toBeChecked();
  await expect(page.getByLabel('T', { exact: true })).toBeChecked();
});

test('points too many for the address of the form are copied by hand', async ({ page, context }) => {
  await context.grantPermissions(['clipboard-read', 'clipboard-write']);
  await crossref(page);
  await page.goto('./contribute/?property=diffusivity&material=tungsten&isotope=H&doi=10.1116/1.1492699');
  await next(page);
  await next(page);
  await page.getByLabel('Data points', { exact: true }).check();
  const points = Array.from({ length: 600 }, (_, k) => `${1000 + k}, ${(1e-9 * (k + 1)).toExponential(3)}`).join('\n');
  await page.getByRole('textbox', { name: 'Data points' }).fill(points);
  await page.getByLabel('Unit of y', { exact: true }).fill('m^2/s');
  await expect(page.getByText('600 rows of 2 numbers')).toBeVisible();
  await expect(page.locator('.plot .own .marker')).toHaveCount(600);
  await next(page);
  await next(page);
  await page.getByRole('button', { name: 'Copy the points' }).click();
  // Windows gives the lines back with CRLF
  expect((await page.evaluate(() => navigator.clipboard.readText())).replaceAll('\r\n', '\n')).toBe(points);
  const href = await page.getByRole('link', { name: 'Open the filled form on GitHub' }).getAttribute('href');
  expect(new URL(href!).searchParams.get('points')).toBeNull();
});

/** A figure of 800 x 600 pixels: 1000/T from 1 to 2 (x 100 to 700), D from 1e-10 to 1e-6 m2/s, log (y 500 to 100) */
const FIGURE = `<svg xmlns="http://www.w3.org/2000/svg" width="800" height="600"><rect width="800" height="600" fill="white"/>
  <path d="M100 100V500H700" fill="none" stroke="black"/><circle cx="220" cy="200" r="5"/><circle cx="400" cy="300" r="5"/><path d="M400 280V320" stroke="black"/></svg>`;

test('points are read from the image of a figure', async ({ page }) => {
  await crossref(page);
  await page.goto('./contribute/?property=diffusivity&material=tungsten&isotope=H&doi=10.1116/1.1492699');
  await next(page);
  await next(page);
  await page.getByLabel('Data points', { exact: true }).check();
  const open = () => page.getByRole('button', { name: 'Read them from a figure' }).click();
  await open();

  const dialog = page.getByRole('dialog');
  await dialog.getByLabel('or choose an image').setInputFiles({ name: 'notes.png', mimeType: 'image/png', buffer: Buffer.from('not an image') });
  await expect(dialog.getByRole('alert')).toContainText('could not be read as an image');
  await dialog.getByLabel('or choose an image').setInputFiles({ name: 'fig3.svg', mimeType: 'image/svg+xml', buffer: Buffer.from(FIGURE) });

  const figure = dialog.getByRole('application');
  await expect(figure).toBeVisible();
  const click = async (x: number, y: number) => {
    const box = (await figure.boundingBox())!;
    await page.mouse.click(box.x + (x / 800) * box.width, box.y + (y / 600) * box.height);
  };
  await dialog.getByLabel('What the x axis shows').selectOption('1000/T (1/K)');
  await dialog.getByLabel('What the labels of the y axis look like').selectOption('log');
  await expect(dialog.getByRole('button', { name: 'Next: the points' })).toBeDisabled();
  // the origin is clicked for both axes
  for (const [x, y] of [[100, 500], [700, 500], [100, 500], [100, 100]] as const) await click(x, y);
  await expect(dialog.locator('[data-key]')).toHaveCount(4);
  await dialog.getByLabel('Value at x1').fill('1');
  await dialog.getByLabel('Value at x2').fill('2');
  await dialog.getByLabel('Value at y1').fill('10^-10');
  await dialog.getByLabel('Value at y2').fill('1e-6');
  await dialog.getByRole('button', { name: 'Next: the points' }).click();

  // the second point first, with its error bar; the rows come in the order of x
  await click(400, 300);
  await dialog.getByRole('button', { name: 'Add its error bar' }).click();
  await click(400, 280);
  await expect(dialog.getByRole('button', { name: 'Use this point' })).toBeDisabled();
  await click(400, 320);
  await click(220, 200);
  // a point too many, removed with the keyboard
  await click(600, 400);
  await expect(dialog.locator('tbody tr')).toHaveCount(3);
  await page.keyboard.press('Delete');
  await dialog.getByRole('button', { name: 'Use these 2 points' }).click();
  await expect(dialog).toHaveCount(0);

  const box = page.getByRole('textbox', { name: 'Data points' });
  const rows = async () => (await box.inputValue()).split('\n').map((l) => l.split(', '));
  const pixel = { x: 1 / 600, y: 10 ** (4 / 400) }; // what one pixel changes
  const [first, second] = await rows();
  const near = (read: string | undefined, value: number) => expect(Math.abs(Math.log(Number(read) / value))).toBeLessThan(2 * Math.log(pixel.y));
  expect(Math.abs(Number(first![0]) - 1.2)).toBeLessThan(2 * pixel.x);
  near(first![1], 1e-7);
  expect(first!.slice(2)).toEqual(['-', '-']);
  expect(Math.abs(Number(second![0]) - 1.5)).toBeLessThan(2 * pixel.x);
  near(second![1], 1e-8);
  near(second![2], 10 ** -8.2);
  near(second![3], 10 ** -7.8);
  await expect(page.getByLabel('x column')).toHaveValue('1000/T (1/K)');
  await expect(page.getByLabel(/^y column/)).toHaveValue('the value');
  await expect(page.getByLabel('Error bar columns')).toHaveValue('where the bar ends (bottom then top)');
  await page.getByLabel('Unit of y', { exact: true }).fill('m^2/s');
  await expect(page.getByText('2 rows of 4 numbers')).toBeVisible();
  await expect(page.locator('.plot .own .marker')).toHaveCount(2);

  // opened again, the figure is as it was left; ten pixels to the right with the keyboard
  await open();
  await expect(dialog.getByText('replaces the 2 rows')).toBeVisible();
  await dialog.getByRole('button', { name: /^Select the point at 1\.5/ }).click();
  await page.keyboard.press('Shift+ArrowRight');
  await dialog.getByRole('button', { name: 'Use these 2 points' }).click();
  expect(Number((await rows())[1]![0]) - Number(second![0])).toBeCloseTo(10 / 600, 3);

  // and all of it reaches the form
  await page.getByLabel('What the uncertainties are').selectOption('the paper does not say');
  await next(page);
  await next(page);
  const href = await page.getByRole('link', { name: 'Open the filled form on GitHub' }).getAttribute('href');
  expect(new URL(href!).searchParams.get('error_bars')).toBe('where the bar ends (bottom then top)');
  expect(new URL(href!).searchParams.get('points')).toBe(await page.evaluate(() => JSON.parse(sessionStorage.getItem('htm-wizard')!).draft.points));
});

test('without scripts, the page points to the GitHub form', async ({ browser }) => {
  const context = await browser.newContext({ javaScriptEnabled: false });
  const page = await context.newPage();
  await page.goto('./contribute/');
  await expect(page.getByRole('link', { name: 'The GitHub form' })).toHaveAttribute('href', /issues\/new\?template=new-record\.yml$/);
  await context.close();
});
