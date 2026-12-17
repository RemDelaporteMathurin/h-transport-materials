import { readFileSync } from 'node:fs';
import { entries as toEntries } from '#lib/data/entries.ts';
import type { Prefill } from '#lib/contribute.ts';
import type { BuiltRecord, Database, Material, SiteData, Source } from '#lib/data/types.ts';
import type { EntryGenerator, PageServerLoad } from './$types';

/** The file of one record, as the website serves it */
interface RecordFile {
  schema_version: string;
  data_version: string;
  record: BuiltRecord;
  source: Source;
  material: Material;
}

// runs when the site is built, on the files pages/build.py wrote
const files = new Map<string, unknown>();
function read<T>(path: string): T {
  if (!files.has(path)) {
    files.set(path, JSON.parse(readFileSync(`${process.env.HTM_SITE ?? '../_site'}/${path}`, 'utf-8')));
  }
  return files.get(path) as T;
}

export const entries: EntryGenerator = () =>
  read<Database>('htm-data.json').records.map((r) => ({ id: r.id.replace(/^htm:/, '') }));

export const load: PageServerLoad = ({ params }) => {
  const site = read<SiteData>('data/dashboard.json');
  const file = read<RecordFile>(`records/${params.id}/record.json`);
  const { record, source } = file;
  const [entry] = toEntries({ ...file, records: [record], sources: [source], materials: [] }, site);
  const { dev } = site;
  return {
    /** entry.record is file.record: written once in the page */
    file,
    entry: entry!,
    property: site.properties.find((p) => p.id === record.property)!,
    ref: site.shown.ref,
    forms: read<Prefill>('data/prefill.json')[record.id],
    difference: dev?.changed.includes(record.id) ? 'changed' : dev?.removed.includes(record.id) ? 'removed' : null
  };
};
