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
  await page.getByLabel('Unit of y').fill('m^2/s');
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

test('without scripts, the page points to the GitHub form', async ({ browser }) => {
  const context = await browser.newContext({ javaScriptEnabled: false });
  const page = await context.newPage();
  await page.goto('./contribute/');
  await expect(page.getByRole('link', { name: 'The GitHub form' })).toHaveAttribute('href', /issues\/new\?template=new-record\.yml$/);
  await context.close();
});
