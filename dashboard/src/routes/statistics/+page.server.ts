import { readFileSync } from 'node:fs';
import { entries as toEntries } from '#lib/data/entries.ts';
import type { Database, SiteData } from '#lib/data/types.ts';
import { nothingChosen, sizes, statistics } from '#lib/statistics.ts';
import type { PageServerLoad } from './$types';

// runs when the site is built: the page reads without a script, for the whole database
const read = <T>(path: string): T =>
  JSON.parse(readFileSync(`${process.env.HTM_SITE ?? '../_site'}/${path}`, 'utf-8')) as T;

export const load: PageServerLoad = () => {
  const site = read<SiteData>('data/dashboard.json');
  const entries = toEntries(read<Database>('htm-data.json'), site);
  return { whole: statistics(entries, nothingChosen(), site), sizes: sizes(site), properties: site.properties };
};
