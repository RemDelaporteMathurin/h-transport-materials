// Copies the built dashboard into the site, next to the files pages/build.py wrote.
import { cpSync, existsSync, rmSync } from 'node:fs';
import { join } from 'node:path';

const site = process.env.HTM_SITE ?? '../_site';

if (!existsSync(join(site, 'data', 'dashboard.json'))) {
  console.error(`${site} does not hold the site: run "python pages/build.py --out _site" first`);
  process.exit(1);
}
// the scripts of the previous build have other names
rmSync(join(site, '_app'), { recursive: true, force: true });
cpSync('build', site, { recursive: true });
console.log(`dashboard installed in ${site}`);
