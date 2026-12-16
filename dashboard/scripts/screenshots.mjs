// Pictures of the built dashboard, to look at a change: npm run serve in
// another terminal, then node scripts/screenshots.mjs <folder>
import { chromium } from '@playwright/test';

const folder = process.argv[2] ?? 'test-results/screenshots';
const address = 'http://localhost:4173/h-transport-materials/next/';
const browser = await chromium.launch();

async function shot(name, options, act = async () => {}) {
  const page = await browser.newPage(options);
  await page.goto(address);
  await page.locator('.plot .main-svg').first().waitFor();
  await act(page);
  await page.evaluate(() => scrollTo(0, 0));
  await page.waitForTimeout(400);
  await page.screenshot({ path: `${folder}/${name}.png` });
  await page.close();
}

const desktop = { viewport: { width: 1440, height: 950 } };
const record = (page) => page.getByRole('button', { name: 'Frauenfelder 1969' }).click();
await shot('explorer', desktop);
await shot('record', desktop, record);
await shot('dark', { ...desktop, colorScheme: 'dark' }, record);
await shot('menu', desktop, (page) => page.getByRole('button', { name: 'Steels' }).click());
await shot('all', desktop, (page) => page.getByRole('button', { name: 'Clear all' }).click());
await shot('phone', { viewport: { width: 375, height: 800 } });
await browser.close();
