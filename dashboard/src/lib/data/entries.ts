import type { BuiltRecord, Database, SiteData, Source } from './types';

/** A record with what the pages show of it ready to use */
export interface Entry {
  id: string;
  /** the id without "htm:", as in file names and addresses */
  file: string;
  record: BuiltRecord;
  source: Source;
  /** e.g. "Frauenfelder 1969" */
  label: string;
  material: string;
  status: string;
  /** y = preExp exp(-energy / kB T), with a zero energy for a single value */
  preExp: number;
  /** eV */
  energy: number;
  /** K; a single temperature twice for a single value */
  range: [number, number] | null;
  unit: string;
  points: { T: number[]; y: number[] } | null;
}

export function label(source: Source): string {
  const people = source.authors?.length ? source.authors : (source.editors ?? []);
  return `${people[0]?.family ?? source.key} ${source.year}`;
}

export function entries(db: Database, site: SiteData): Entry[] {
  const sources = new Map(db.sources.map((s) => [s.key, s]));
  const units = new Map(site.properties.flatMap((p) => p.laws.map((law) => [`${p.id} ${law.id}`, law.unit])));
  return db.records.map((record) => {
    const source = sources.get(record.source.key);
    if (!source) throw new Error(`${record.id}: no source ${record.source.key}`);
    const n = record.normalized;
    const constant = n.selected === 'constant';
    return {
      id: record.id,
      file: record.id.replace(/^htm:/, ''),
      record,
      source,
      label: label(source),
      material: site.materials[record.material]?.name ?? record.material,
      status: record.curation.status ?? 'draft',
      preExp: constant ? n.value.value : n.pre_exp.value,
      energy: constant ? 0 : n.act_energy.value,
      range: constant ? [n.temperature.value, n.temperature.value] : (n.range?.value ?? null),
      unit: units.get(`${record.property} ${record.law ?? null}`) ?? '',
      points: !constant && n.points ? { T: n.points.T.value, y: n.points.y.value } : null
    };
  });
}
