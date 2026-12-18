import { siteFile } from '#lib/links.ts';
import type { Prefill } from '#lib/contribute.ts';
import type { ContributeData, Database, SiteData } from './types';

/** The files read so far: the explorer and the search share the databases */
const files = new Map<string, Promise<unknown>>();

async function read(path: string): Promise<unknown> {
  const response = await fetch(siteFile(path));
  if (!response.ok) throw new Error(`${path}: ${response.status} ${response.statusText}`);
  return response.json();
}
function json<T>(path: string): Promise<T> {
  let file = files.get(path);
  if (!file) {
    file = read(path);
    files.set(path, file);
    file.catch(() => files.delete(path)); // to try again later
  }
  return file as Promise<T>;
}

export const loadSite = () => json<SiteData>('data/dashboard.json');
/** The database the site shows: the latest release */
export const loadDatabase = () => json<Database>('htm-data.json');
/** The state of the main branch, not released */
export const loadMain = () => json<Database>('data/dev/htm-data.json');
/** What the contribution forms of each record start with */
/** The new-record form and its units, for the contribution wizard */
export const loadContribute = () => json<ContributeData>('data/contribute.json');
export const loadPrefill = (main: boolean) => json<Prefill>(main ? 'data/dev/prefill.json' : 'data/prefill.json');
