import { siteFile } from '#lib/links.ts';
import type { Prefill } from '#lib/contribute.ts';
import type { Database, SiteData } from './types';

async function json<T>(path: string): Promise<T> {
  const response = await fetch(siteFile(path));
  if (!response.ok) throw new Error(`${path}: ${response.status} ${response.statusText}`);
  return response.json();
}

export const loadSite = () => json<SiteData>('data/dashboard.json');
/** The database the site shows: the latest release */
export const loadDatabase = () => json<Database>('htm-data.json');
/** The state of the main branch, not released */
export const loadMain = () => json<Database>('data/dev/htm-data.json');
/** What the contribution forms of each record start with */
export const loadPrefill = (main: boolean) => json<Prefill>(main ? 'data/dev/prefill.json' : 'data/prefill.json');
