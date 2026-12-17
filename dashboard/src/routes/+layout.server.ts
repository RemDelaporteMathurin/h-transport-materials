import { readFileSync } from 'node:fs';
import type { SiteData } from '#lib/data/types.ts';

/** Runs when the site is built: the versions written in the pages are those of
 * the files built with them. */
export function load() {
  const path = `${process.env.HTM_SITE ?? '../_site'}/data/dashboard.json`;
  let data: SiteData;
  try {
    data = JSON.parse(readFileSync(path, 'utf-8'));
  } catch (cause) {
    throw new Error(`cannot read ${path}: run "python pages/build.py --out _site" first`, { cause });
  }
  return { version: data.shown.version, site: data.site, repository: data.repository, released: data.dev !== null };
}
