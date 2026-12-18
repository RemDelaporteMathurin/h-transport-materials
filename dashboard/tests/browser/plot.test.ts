import { expect, test, type Page } from '@playwright/test';

async function open(page: Page, view = '') {
  await page.goto(`./${view}`);
  await expect(page.locator('.plot .curve').first()).toBeVisible();
}

const plotArea = (page: Page) => page.locator('.plot rect.catch');
/** a point of the first curve in focus, in the coordinates of the page */
async function onCurve(page: Page) {
  const d = (await page.locator('.plot .curve path').first().getAttribute('d'))!;
  const [px, py] = d.slice(1).split(/[LM]/)[0]!.split(',').map(Number);
  const svg = (await page.locator('.plot svg').boundingBox())!;
  // the curves are drawn inside a group moved by the margins of the plot
  return { x: svg.x + 78 + px!, y: svg.y + 12 + py! };
}

test('the nearest point answers the pointer, and a click opens its record', async ({ page }) => {
  await open(page, '?property=diffusivity&material=tungsten');
  const at = await onCurve(page);
  await page.mouse.move(at.x, at.y);
  await expect(page.locator('.plot .tip')).toContainText(/Tungsten, [HDT]/);
  await expect(page.locator('.plot .tip')).toContainText(/\d+ K: .+ m²\/s/);
  await page.mouse.click(at.x, at.y);
  await expect(page.getByRole('complementary', { name: 'Record' })).toBeVisible();
  await expect(page).toHaveURL(/#htm:W-D-/);
});

test('dragging zooms, and the whole range comes back', async ({ page }) => {
  await open(page, '?property=diffusivity&material=tungsten');
  const ticks = () => page.locator('.plot .tick').allTextContents();
  const before = await ticks();
  const box = (await plotArea(page).boundingBox())!;
  await page.mouse.move(box.x + box.width * 0.3, box.y + box.height * 0.3);
  await page.mouse.down();
  await page.mouse.move(box.x + box.width * 0.6, box.y + box.height * 0.6, { steps: 5 });
  await page.mouse.up();
  await expect(page.getByRole('button', { name: 'Show everything' })).toBeVisible();
  await expect.poll(ticks).not.toEqual(before);
  await page.getByRole('button', { name: 'Show everything' }).click();
  await expect.poll(ticks).toEqual(before);
  await expect(page.getByRole('button', { name: 'Show everything' })).toHaveCount(0);
});

test('the plot can be downloaded as an image', async ({ page }) => {
  await open(page, '?property=diffusivity&material=tungsten');
  const download = page.waitForEvent('download');
  await page.getByRole('button', { name: 'Download image' }).click();
  const file = await download;
  expect(file.suggestedFilename()).toBe('htm-diffusivity.png');
  const bytes = Buffer.concat(await (await file.createReadStream()).toArray());
  expect(bytes.subarray(1, 4).toString()).toBe('PNG');
  // the curves are in it, in the colour of tungsten
  const colour = await page.evaluate(() => getComputedStyle(document.documentElement).getPropertyValue('--series-1').trim());
  const coloured = await page.evaluate(
    async ([png, hex]) => {
      const image = new Image();
      image.src = `data:image/png;base64,${png}`;
      await image.decode();
      const canvas = document.createElement('canvas');
      [canvas.width, canvas.height] = [image.width, image.height];
      const context = canvas.getContext('2d')!;
      context.drawImage(image, 0, 0);
      const { data } = context.getImageData(0, 0, image.width, image.height);
      const [r, g, b] = [1, 3, 5].map((k) => parseInt(hex!.slice(k, k + 2), 16));
      let n = 0;
      for (let k = 0; k < data.length; k += 4) {
        if (Math.abs(data[k]! - r!) < 12 && Math.abs(data[k + 1]! - g!) < 12 && Math.abs(data[k + 2]! - b!) < 12) n++;
      }
      return n;
    },
    [bytes.toString('base64'), colour]
  );
  expect(coloured).toBeGreaterThan(500);
});

/** The drawings of the curves, sampled while they change */
async function frames(page: Page) {
  const seen = new Set<string>();
  for (let k = 0; k < 12; k++) {
    seen.add(await page.locator('.plot .curve path').evaluateAll((paths) => paths.map((p) => p.getAttribute('d')).join()));
    await page.waitForTimeout(40);
  }
  return seen.size;
}

test('adding a material moves the records shown with the axes, unless the reader asks for less motion', async ({ page }) => {
  await open(page, '?property=diffusivity&material=tungsten');
  await page.getByRole('button', { name: 'Steels' }).click();
  await page.getByRole('menuitemcheckbox', { name: /^316L steel/ }).click();
  await page.keyboard.press('Escape');
  expect(await frames(page)).toBeGreaterThan(2);

  await page.emulateMedia({ reducedMotion: 'reduce' });
  await page.getByRole('button', { name: 'Remove 316L steel' }).click();
  expect(await frames(page)).toBeLessThanOrEqual(2);
});

test('a change of property redraws at once', async ({ page }) => {
  await open(page, '?property=diffusivity&material=tungsten');
  await page.getByRole('button', { name: /^Solubility/ }).click();
  expect(await frames(page)).toBeLessThanOrEqual(2);
});
