// Pictures of the built dashboard, to look at a change: npm run serve in
// another terminal, then node scripts/screenshots.mjs <folder>
import { chromium } from '@playwright/test';

const folder = process.argv[2] ?? 'test-results/screenshots';
const address = `http://localhost:${process.env.PORT ?? 4173}/h-transport-materials/`;
const browser = await chromium.launch();

async function shot(name, options, act = async () => {}, view = '') {
  const page = await browser.newPage(options);
  await page.goto(address + view);
  if (!view.startsWith('help')) await page.locator('.plot .main-svg').first().waitFor();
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
await shot('filters', desktop, (page) => page.getByRole('button', { name: /^Published/ }).click(), '?property=diffusivity&year=1960-2000');
await shot('main', desktop, undefined, '?property=diffusivity&db=main');
for (const colour of ['author', 'year', 'isotope', 'method'])
  await shot(`colour-${colour}`, desktop, undefined, `?property=diffusivity&material=tungsten,iron&colour=${colour}&mean=yes`);
await shot('year-dark', { ...desktop, colorScheme: 'dark' }, undefined, '?property=diffusivity&colour=year');
await shot('panel', { viewport: { width: 1440, height: 1900 } }, undefined, '#htm:Fe-D-H-addach2005');
await shot('record-page', { viewport: { width: 1440, height: 1300 } }, undefined, 'records/Fe-D-H-addach2005/');
await shot('record-page-dark', { ...desktop, colorScheme: 'dark' }, undefined, 'records/W-D-H-frauenfelder1969/');
await shot('record-page-phone', { viewport: { width: 375, height: 1400 } }, undefined, 'records/LiPb-D-H-fauvet1988/');
await shot('help', { viewport: { width: 1440, height: 1500 } }, undefined, 'help/#mean');
await shot('help-phone', { viewport: { width: 375, height: 900 } }, undefined, 'help/');
const find = (text) => async (page) => {
  await page.getByRole('searchbox').fill(text);
  await page.locator('.results li').first().waitFor();
};
await shot('search', desktop, find('tungsten permeation'));
await shot('search-dark', { ...desktop, colorScheme: 'dark' }, find('typo'));
await shot('search-phone', { viewport: { width: 375, height: 800 } }, find('traps'));
await shot('phone', { viewport: { width: 375, height: 800 } });
await browser.close();
