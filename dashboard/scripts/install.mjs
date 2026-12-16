// Copies the built dashboard into the site pages/build.py wrote, in the folder
// it is served from (FOLDER in vite.config.ts, read back from the build).
import { cpSync, existsSync, readFileSync, rmSync } from 'node:fs';
import { join } from 'node:path';

const site = process.env.HTM_SITE ?? '../_site';
const folder = readFileSync('vite.config.ts', 'utf-8').match(/^const FOLDER = '(.*)';/m)[1];

if (!existsSync(join(site, 'data', 'dashboard.json'))) {
  console.error(`${site} does not hold the site: run "python pages/build.py --out _site" first`);
  process.exit(1);
}
const target = join(site, folder);
if (folder) rmSync(target, { recursive: true, force: true });
cpSync('build', target, { recursive: true });
console.log(`dashboard installed in ${target}`);
