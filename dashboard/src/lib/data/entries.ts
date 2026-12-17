import type { Band } from '../arrhenius.ts';
import type { BuiltRecord, Database, Interval, Normalized, SiteData, Source } from './types';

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
  /** y = preExp exp(-energy / kB T), with a zero energy for a single value */
  preExp: number;
  /** eV */
  energy: number;
  /** K; a single temperature twice for a single value */
  range: [number, number] | null;
  unit: string;
  points: { T: number[]; y: number[]; errors: Interval<(number | null)[]> | null } | null;
  /** uncertainty band of the law, when there is one */
  band: Band | null;
}

function band(n: Normalized): Band | null {
  if (n.selected === 'constant') return null;
  const s = n.htm_refit?.statistics;
  if (n.selected === 'htm_refit' && s) {
    return {
      from: 'fit',
      n: s.n,
      lnPreExp: s.ln_pre_exp_std_error,
      energy: s.act_energy_std_error.value,
      correlation: s.correlation,
      t95: s.t95
    };
  }
  const law = n.uncertainty?.law;
  return law ? { from: 'paper', low: law.low, high: law.high, meaning: law.meaning } : null;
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
      preExp: constant ? n.value.value : n.pre_exp.value,
      energy: constant ? 0 : n.act_energy.value,
      range: constant ? [n.temperature.value, n.temperature.value] : (n.range?.value ?? null),
      unit: units.get(`${record.property} ${record.law ?? null}`) ?? '',
      points: !constant && n.points ? { T: n.points.T.value, y: n.points.y.value, errors: n.points.y_error ?? null } : null,
      band: band(n)
    };
  });
}
