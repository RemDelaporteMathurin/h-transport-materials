// What the explorer shows, and how it is written in the address. People share
// and cite these addresses: keep reading the old ones when adding to them.
import { COLOURINGS, type Colouring } from './colours.ts';
import type { Entry } from './data/entries.ts';
import type { Isotope, Law, Property, PropertyInfo } from './data/types.ts';

export const ISOTOPES: Isotope[] = ['H', 'D', 'T'];

export interface Filters {
  property: Property;
  /** null for the properties that have no law */
  law: Law;
  /** material ids, in the order they were chosen; empty for every material */
  materials: string[];
  isotopes: Isotope[];
  /** null for every status */
  statuses: string[] | null;
  /** first and last publication year, both included; null when open */
  years: [number | null, number | null];
  /** 1000/T on the horizontal axis, rather than T */
  inverse: boolean;
  points: boolean;
  /** the mean law of the records shown */
  mean: boolean;
  colour: Colouring;
  /** the state of the main branch, rather than the latest release */
  main: boolean;
  /** id of the record that is open */
  record: string | null;
}

export function everything(property: Property, properties: PropertyInfo[]): Filters {
  return {
    property,
    law: properties.find((p) => p.id === property)?.laws[0]?.id ?? null,
    materials: [],
    isotopes: [...ISOTOPES],
    statuses: null,
    years: [null, null],
    inverse: true,
    points: true,
    mean: false,
    colour: 'material',
    main: false,
    record: null
  };
}

/** Reads an address. A value it does not know falls back to the default,
 * except for materials and statuses: a link to a material that no longer
 * exists has to show nothing, not everything. */
export function parse(search: string, hash: string, properties: PropertyInfo[]): Filters {
  const query = new URLSearchParams(search);
  const list = (name: string) => [
    ...new Set(
      (query.get(name) ?? '')
        .split(',')
        .map((v) => v.trim())
        .filter(Boolean)
    )
  ];
  const info = properties.find((p) => p.id === query.get('property')) ?? properties[0];
  if (!info) throw new Error('the database has no property');
  const filters = everything(info.id, properties);

  filters.law = info.laws.find((l) => l.id !== null && l.id === query.get('law'))?.id ?? filters.law;
  filters.materials = list('material');
  const isotopes = list('isotope').map((i) => i.toUpperCase());
  if (ISOTOPES.some((i) => isotopes.includes(i))) filters.isotopes = ISOTOPES.filter((i) => isotopes.includes(i));
  const statuses = list('status');
  if (statuses.length) filters.statuses = statuses;
  const years = (query.get('year') ?? '').match(/^(\d{4})?(-)?(\d{4})?$/);
  if (years) {
    const [, first, dash, last] = years;
    const from = first ? Number(first) : null;
    filters.years = [from, last ? Number(last) : dash ? null : from];
  }
  filters.inverse = query.get('x') !== 'T';
  filters.points = query.get('points') !== 'no';
  filters.mean = query.get('mean') === 'yes';
  filters.colour = COLOURINGS.find((c) => c.id === query.get('colour'))?.id ?? 'material';
  filters.main = query.get('db') === 'main';
  filters.record = readRecord(hash);
  return filters;
}

function readRecord(hash: string): string | null {
  try {
    const id = decodeURIComponent(hash.replace(/^#/, ''));
    return id.startsWith('htm:') ? id : null;
  } catch {
    return null; // a truncated % sequence
  }
}

/** The address of a view: what differs from the default, and always the
 * property, so that an address is never empty */
export function format(filters: Filters, properties: PropertyInfo[]): string {
  const query: [string, string][] = [['property', filters.property]];
  const add = (name: string, value: string) => query.push([name, value]);
  if (filters.law && (properties.find((p) => p.id === filters.property)?.laws.length ?? 0) > 1) add('law', filters.law);
  if (filters.materials.length) add('material', filters.materials.join(','));
  if (filters.isotopes.length < ISOTOPES.length) add('isotope', filters.isotopes.join(','));
  if (filters.statuses) add('status', filters.statuses.join(','));
  const [from, to] = filters.years;
  if (from !== null || to !== null) add('year', from === to ? String(from) : `${from ?? ''}-${to ?? ''}`);
  if (!filters.inverse) add('x', 'T');
  if (!filters.points) add('points', 'no');
  if (filters.mean) add('mean', 'yes');
  if (filters.colour !== 'material') add('colour', filters.colour);
  if (filters.main) add('db', 'main');
  // commas stay readable: they are allowed as they are
  const search = query.map(([k, v]) => `${k}=${encodeURIComponent(v).replaceAll('%2C', ',')}`).join('&');
  return `?${search}${filters.record ? `#${filters.record}` : ''}`;
}

type Choice = 'materials' | 'statuses';

/** Whether a record is shown; "except" leaves one choice out, to count what
 * each of its options would show */
export function matches(entry: Entry, f: Filters, except?: Choice): boolean {
  const r = entry.record;
  const [from, to] = f.years;
  return (
    r.property === f.property &&
    (r.law ?? null) === f.law &&
    f.isotopes.includes(r.isotope) &&
    (from === null || entry.source.year >= from) &&
    (to === null || entry.source.year <= to) &&
    (except === 'statuses' || f.statuses === null || f.statuses.includes(entry.status)) &&
    (except === 'materials' || f.materials.length === 0 || f.materials.includes(r.material))
  );
}

/** The same view, widened as little as needed to show a record, and that record open */
export function reveal(f: Filters, entry: Entry): Filters {
  const r = entry.record;
  const { year } = entry.source;
  const [from, to] = f.years;
  const add = <T>(list: T[], value: T) => (list.includes(value) ? list : [...list, value]);
  return {
    ...f,
    property: r.property,
    law: r.law ?? null,
    materials: f.materials.length ? add(f.materials, r.material) : [],
    isotopes: ISOTOPES.filter((i) => i === r.isotope || f.isotopes.includes(i)),
    statuses: f.statuses && add(f.statuses, entry.status),
    years: [from === null ? null : Math.min(from, year), to === null ? null : Math.max(to, year)],
    record: entry.id
  };
}
