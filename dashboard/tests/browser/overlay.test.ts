import { expect, test } from '@playwright/test';

test("a reader's data is drawn over the records, and stays for the tab", async ({ page }) => {
  await page.goto('./?property=diffusivity&material=tungsten');
  await page.getByRole('button', { name: 'Add your data' }).click();
  const dialog = page.getByRole('dialog', { name: 'Your data on the plot' });
  await dialog.getByLabel('Paste the table').fill('T (C);D (cm2/s)\n327;1,2e-5\n427;3,4e-5\n527;-1');
  await expect(dialog.getByRole('status')).toContainText('3 rows of 2 numbers, 1 line left out (line 1)');
  await expect(dialog.getByRole('status')).toContainText('1 point is zero or negative and not drawn');
  await dialog.getByLabel('Temperature in').selectOption({ label: '°C' });
  await dialog.getByLabel('Diffusivity in').selectOption({ label: 'cm²/s' });
  await dialog.getByLabel('Name').fill('My thesis');
  await dialog.getByRole('button', { name: 'Add 2 points to the plot' }).click();
  await expect(dialog).toBeHidden();

  const chip = page.getByRole('button', { name: 'Remove My thesis' });
  await expect(chip).toContainText('2 points');
  await expect(page.locator('.plot .own .marker')).toHaveCount(2);
  // 327 °C is 600.15 K, and 1.2e-5 cm²/s is 1.2e-9 m²/s
  await page.locator('.plot .own .marker').first().hover({ force: true }); // the layer above answers the pointer
  await expect(page.locator('.plot .tip')).toContainText('600 K: 1.20 × 10⁻⁹ m²/s');

  // kept while the tab is open, and only for the property it belongs to
  await page.reload();
  await expect(chip).toBeVisible();
  await page.getByRole('button', { name: /^Solubility/ }).click();
  await expect(page.locator('.plot .own .marker')).toHaveCount(0);
  await expect(page.getByText('1 more dataset for other properties')).toBeVisible();
  await page.getByRole('button', { name: /^Diffusivity/ }).click();
  await chip.click();
  await expect(page.locator('.plot .own .marker')).toHaveCount(0);
});

test('a file can be chosen, and Escape leaves without adding', async ({ page }) => {
  await page.goto('./?property=diffusivity&material=tungsten');
  await page.getByRole('button', { name: 'Add your data' }).click();
  const dialog = page.getByRole('dialog');
  await dialog.getByLabel('or choose a file').setInputFiles({ name: 'run-12.csv', mimeType: 'text/csv', buffer: Buffer.from('600,1e-9\n700,2e-9\n') });
  await expect(dialog.getByLabel('Name')).toHaveValue('run-12');
  await expect(dialog.getByRole('button', { name: 'Add 2 points to the plot' })).toBeEnabled();
  await page.keyboard.press('Escape');
  await expect(dialog).toBeHidden();
  await expect(page.getByRole('button', { name: 'Add your data' })).toBeFocused();
  await expect(page.locator('.plot .own .marker')).toHaveCount(0);
});

test('sample data shows how it works, and the Arrhenius fit can be drawn', async ({ page }) => {
  await page.goto('./?property=diffusivity&material=tungsten');
  await page.getByRole('button', { name: 'Add your data' }).click();
  const dialog = page.getByRole('dialog');
  await dialog.getByRole('button', { name: 'Sample data' }).click();
  await expect(dialog.getByLabel('Paste the table')).toHaveValue(/^# Sample data: invented values scattered at random around the mean law of the \d+ records shown/);
  await expect(dialog.getByLabel('Name')).toHaveValue('Sample data');
  await dialog.getByRole('button', { name: /^Add [678] points to the plot$/ }).click();

  const fit = page.getByRole('checkbox', { name: 'Arrhenius fit' });
  await expect(fit).not.toBeChecked();
  await expect(page.locator('.plot .own-fit')).toHaveCount(0);
  await fit.check();
  await expect(page.locator('.plot .own-fit')).toHaveCount(1);
  await expect(page.getByRole('button', { name: 'Remove Sample data' })).toContainText(/[678] points: [\d.]+( × 10[⁻⁰¹²³⁴⁵⁶⁷⁸⁹]+)? m²\/s, [\d.]+ eV/);
  await page.reload();
  await expect(page.getByRole('checkbox', { name: 'Arrhenius fit' })).toBeChecked();
  await expect(page.locator('.plot .own-fit')).toHaveCount(1);
});
