// What the statistics page counts, and how its view is written in the address.
// It counts the records the build wrote and computes no value of the database.
// The parameters it shares with the explorer have the same names and syntax.
import { assignSlots, GREY, SLOTS } from './colours.ts';
import type { Entry } from './data/entries.ts';
import type { Counts, Isotope, Law, Property, PropertyInfo, SiteData, Source } from './data/types.ts';
import { everything, format, ISOTOPES, type Filters } from './filters.ts';

export type Split = 'none' | 'material' | 'isotope' | 'property';
export const SPLITS: { id: Split; label: string }[] = [
  { id: 'none', label: 'Nothing' },
  { id: 'material', label: 'Material' },
  { id: 'isotope', label: 'Isotope' },
  { id: 'property', label: 'Property' }
];

export interface StatisticsFilters {
  /** null for every property */
  property: Property | null;
  /** material ids, in the order they were chosen; empty for every material */
  materials: string[];
  isotopes: Isotope[];
  /** first and last publication year, both included; null when open */
  years: [number | null, number | null];
  /** the state of the main branch, rather than the latest release */
  main: boolean;
  /** papers per decade rather than per year */
  decades: boolean;
  /** one series per material, isotope or property in the charts of papers */
  split: Split;
  /** a column of the coverage map per property and isotope, rather than per property */
  coverIsotopes: boolean;
}

export function nothingChosen(): StatisticsFilters {
  return { property: null, materials: [], isotopes: [...ISOTOPES], years: [null, null], main: false, decades: false, split: 'none', coverIsotopes: false };
}

/** Reads an address. A value it does not know falls back to the default. */
export function parseStatistics(search: string, properties: PropertyInfo[]): StatisticsFilters {
  const query = new URLSearchParams(search);
  const list = (name: string) => [
    ...new Set(
      (query.get(name) ?? '')
        .split(',')
        .map((v) => v.trim())
        .filter(Boolean)
    )
  ];
  const f = nothingChosen();
  f.property = properties.find((p) => p.id === query.get('property'))?.id ?? null;
  f.materials = list('material');
  const isotopes = list('isotope').map((i) => i.toUpperCase());
  if (ISOTOPES.some((i) => isotopes.includes(i))) f.isotopes = ISOTOPES.filter((i) => isotopes.includes(i));
  const years = (query.get('year') ?? '').match(/^(\d{4})?(-)?(\d{4})?$/);
  if (years) {
    const [, first, dash, last] = years;
    const from = first ? Number(first) : null;
    f.years = [from, last ? Number(last) : dash ? null : from];
  }
  f.main = query.get('db') === 'main';
  f.decades = query.get('by') === 'decade';
  f.split = SPLITS.find((s) => s.id === query.get('split'))?.id ?? 'none';
  f.coverIsotopes = query.get('coverage') === 'isotope';
  return f;
}

/** The address of a view: what differs from the default */
export function formatStatistics(f: StatisticsFilters): string {
  const query: [string, string][] = [];
  const add = (name: string, value: string) => query.push([name, value]);
  if (f.property) add('property', f.property);
  if (f.materials.length) add('material', f.materials.join(','));
  if (f.isotopes.length < ISOTOPES.length) add('isotope', f.isotopes.join(','));
  const [from, to] = f.years;
  if (from !== null || to !== null) add('year', from === to ? String(from) : `${from ?? ''}-${to ?? ''}`);
  if (f.main) add('db', 'main');
  if (f.decades) add('by', 'decade');
  if (f.split !== 'none') add('split', f.split);
  if (f.coverIsotopes) add('coverage', 'isotope');
  const search = query.map(([k, v]) => `${k}=${encodeURIComponent(v).replaceAll('%2C', ',')}`).join('&');
  return search ? `?${search}` : '';
}

/** Whether a record is counted; "except" leaves the materials out, to count
 * what each of its options would add */
export function counted(entry: Entry, f: StatisticsFilters, except?: 'materials'): boolean {
  const r = entry.record;
  const [from, to] = f.years;
  return (
    (f.property === null || r.property === f.property) &&
    f.isotopes.includes(r.isotope) &&
    (from === null || entry.source.year >= from) &&
    (to === null || entry.source.year <= to) &&
    (except === 'materials' || f.materials.length === 0 || f.materials.includes(r.material))
  );
}

/** Where a source was published: the journal of an article, or the kind of source */
export function venue(source: Source): string {
  const journal = source.journal?.trim();
  switch (source.type) {
    case 'article':
      return journal || 'Journal not given';
    case 'conference':
      return journal || 'Conference proceedings';
    case 'report':
      return 'Reports';
    case 'thesis':
      return 'Theses';
    case 'book':
    case 'chapter':
      return 'Books and chapters';
    default:
      return 'Other kinds of source';
  }
}

export const decade = (year: number) => `${Math.floor(year / 10) * 10}s`;

/** One series of bars; colour is a CSS variable */
export interface Series {
  name: string;
  colour: string;
  values: number[];
}
export interface Bars {
  categories: string[];
  series: Series[];
  /** what a bar counts; "items" when the series count different things */
  unit: 'records' | 'papers' | 'items';
}

const ACCENT = 'var(--accent)';
const slot = (k: number) => `var(--series-${k})`;

/** Counts records, or papers (each source once), per category and per series */
export function count(
  entries: Entry[],
  category: (e: Entry) => string,
  unit: 'records' | 'papers',
  series: (e: Entry) => string = () => ''
): Map<string, Map<string, number>> {
  const seen = new Set<string>();
  const out = new Map<string, Map<string, number>>();
  for (const e of entries) {
    const [s, c] = [series(e), category(e)];
    if (unit === 'papers') {
      const key = JSON.stringify([s, c, e.source.key]);
      if (seen.has(key)) continue;
      seen.add(key);
    }
    const row = out.get(s) ?? new Map<string, number>();
    row.set(c, (row.get(c) ?? 0) + 1);
    out.set(s, row);
  }
  return out;
}

/** The series a chart is split into: their names in order, their colours, and
 * which one a record belongs to */
interface Splitting {
  of: (e: Entry) => string;
  names: string[];
  colours: Map<string, string>;
}

const OTHER_MATERIALS = 'Other materials';

/** The series do not depend on the other filters: a series keeps its place and
 * its colour while they change, so that its bars can move rather than be redrawn.
 * "entries" is the whole database. */
function splitting(entries: Entry[], f: StatisticsFilters, site: SiteData): Splitting {
  if (f.split === 'isotope') {
    // the colours of the isotopes in the explorer
    return { of: (e) => e.record.isotope, names: [...ISOTOPES], colours: new Map(ISOTOPES.map((i, k) => [i, slot(k + 1)])) };
  }
  if (f.split === 'property') {
    const label = new Map(site.properties.map((p) => [p.id, p.label]));
    const names = f.property ? [label.get(f.property) ?? f.property] : site.properties.map((p) => p.label);
    return {
      of: (e) => label.get(e.record.property) ?? e.record.property,
      names,
      colours: new Map(site.properties.map((p, k) => [p.label, slot(k + 1)]))
    };
  }
  // materials: those chosen, in the explorer's colours; or else the eight with most records, and the rest together
  const name = (id: string) => site.materials[id]?.name ?? id;
  let ids = f.materials;
  if (!ids.length) {
    const n = new Map<string, number>();
    for (const e of entries) n.set(e.record.material, (n.get(e.record.material) ?? 0) + 1);
    ids = [...n.keys()].sort((a, b) => n.get(b)! - n.get(a)! || name(a).localeCompare(name(b))).slice(0, SLOTS);
  }
  const slots = assignSlots(ids);
  const kept = new Set(ids);
  const names = ids.map(name);
  const colours = new Map(ids.map((id) => [name(id), slot(slots.get(id) ?? 0)]));
  if (!f.materials.length) {
    names.push(OTHER_MATERIALS);
    colours.set(OTHER_MATERIALS, GREY);
  }
  return { of: (e) => (kept.has(e.record.material) ? name(e.record.material) : OTHER_MATERIALS), names, colours };
}

function bars(
  entries: Entry[],
  categories: string[],
  category: (e: Entry) => string,
  unit: 'records' | 'papers',
  split?: Splitting
): Bars {
  const counts = count(entries, category, unit, split?.of);
  if (!split) {
    const row = counts.get('') ?? new Map<string, number>();
    return { categories, unit, series: [{ name: unit, colour: ACCENT, values: categories.map((c) => row.get(c) ?? 0) }] };
  }
  return {
    categories,
    unit,
    series: split.names.map((name) => ({
      name,
      colour: split.colours.get(name) ?? GREY,
      values: categories.map((c) => counts.get(name)?.get(c) ?? 0)
    }))
  };
}

const TOP_VENUES = 12;

export interface Statistics {
  totals: { records: number; materials: number; papers: number; points: number };
  property: Bars;
  group: Bars;
  isotope: Bars;
  years: Bars;
  venues: Bars;
  coverage: Coverage;
}

/** Everything the page shows of the records counted */
export function statistics(entries: Entry[], f: StatisticsFilters, site: SiteData): Statistics {
  const shown = entries.filter((e) => counted(e, f));
  const split = f.split === 'none' ? undefined : splitting(entries, f, site);
  const label = new Map(site.properties.map((p) => [p.id, p.label]));
  const group = (e: Entry) => site.materials[e.record.material]?.group ?? 'Other';

  // the years of the whole database, within those chosen: the axis holds still while
  // other filters change, and the bars grow or shrink in place
  const [from, to] = f.years;
  const years = entries.map((e) => e.source.year).filter((y) => (from === null || y >= from) && (to === null || y <= to));
  let periods: string[] = [];
  if (years.length) {
    const [first, last] = [Math.min(...years), Math.max(...years)];
    const step = f.decades ? 10 : 1;
    const start = f.decades ? Math.floor(first / 10) * 10 : first;
    for (let y = start; y <= last; y += step) periods.push(f.decades ? decade(y) : String(y));
  }
  const period = (e: Entry) => (f.decades ? decade(e.source.year) : String(e.source.year));

  // the venues with most papers, the others together
  const papers = count(shown, (e) => venue(e.source), 'papers').get('') ?? new Map<string, number>();
  const ranked = [...papers.keys()].sort((a, b) => papers.get(b)! - papers.get(a)! || a.localeCompare(b));
  const top = new Set(ranked.slice(0, TOP_VENUES));
  const rest = ranked.length - top.size;
  const other = `${rest} other ${rest === 1 ? 'venue' : 'venues'}`;
  const venueOf = (e: Entry) => (top.has(venue(e.source)) ? venue(e.source) : other);

  return {
    totals: {
      records: shown.length,
      materials: new Set(shown.map((e) => e.record.material)).size,
      papers: new Set(shown.map((e) => e.source.key)).size,
      points: shown.filter((e) => e.points).length
    },
    property: bars(
      shown,
      site.properties.map((p) => p.label),
      (e) => label.get(e.record.property) ?? e.record.property,
      'records'
    ),
    group: bars(
      shown,
      site.material_groups.filter((g) => entries.some((e) => group(e) === g)),
      group,
      'records'
    ),
    isotope: bars(shown, [...ISOTOPES], (e) => e.record.isotope, 'records'),
    years: bars(shown, periods, period, 'papers', split),
    venues: bars(shown, rest ? [...top, other] : [...top], venueOf, 'papers', split),
    coverage: coverage(entries, f, site)
  };
}

export interface CoverageColumn {
  property: Property;
  /** null when the column counts every isotope chosen */
  isotope: Isotope | null;
}
export interface CoverageCell {
  records: number;
  /** of a property with two laws, the law of most of these records, for the
   * explorer to open on them */
  law: Law;
}
export interface CoverageRow {
  material: string;
  name: string;
  records: number;
  cells: CoverageCell[];
}
export interface Coverage {
  columns: CoverageColumn[];
  groups: { group: string; rows: CoverageRow[] }[];
}

/** Records per material and property (and isotope): the materials of the
 * records counted, by kind of material, those with most records first. Every
 * filter applies but the property, since the properties are the columns. */
export function coverage(entries: Entry[], f: StatisticsFilters, site: SiteData): Coverage {
  const columns: CoverageColumn[] = site.properties.flatMap((p): CoverageColumn[] =>
    f.coverIsotopes ? f.isotopes.map((isotope) => ({ property: p.id, isotope })) : [{ property: p.id, isotope: null }]
  );
  const column = (e: Entry) =>
    columns.findIndex((c) => c.property === e.record.property && (c.isotope === null || c.isotope === e.record.isotope));
  const counts = new Map<string, Map<Law, number>[]>();
  for (const e of entries) {
    if (!counted(e, { ...f, property: null })) continue;
    const k = column(e);
    if (k < 0) continue;
    const row = counts.get(e.record.material) ?? columns.map(() => new Map<Law, number>());
    const law = e.record.law ?? null;
    row[k]!.set(law, (row[k]!.get(law) ?? 0) + 1);
    counts.set(e.record.material, row);
  }
  const name = (id: string) => site.materials[id]?.name ?? id;
  const rows: (CoverageRow & { group: string })[] = [...counts].map(([material, laws]) => {
    const cells = laws.map((byLaw) => {
      const ranked = [...byLaw].sort((a, b) => b[1] - a[1]);
      return { records: ranked.reduce((sum, [, n]) => sum + n, 0), law: ranked[0]?.[0] ?? null };
    });
    return {
      material,
      name: name(material),
      group: site.materials[material]?.group ?? 'Other',
      records: cells.reduce((sum, c) => sum + c.records, 0),
      cells
    };
  });
  rows.sort((a, b) => b.records - a.records || a.name.localeCompare(b.name));
  const groups = [...site.material_groups, 'Other']
    .map((group) => ({ group, rows: rows.filter((r) => r.group === group).map(({ group: _, ...r }) => r) }))
    .filter((g) => g.rows.length);
  return { columns, groups };
}

/** Steps of the colour of a cell: 1, 2-3, 4-7, 8-15, 16 or more records */
export const COVERAGE_STEPS = [1, 2, 4, 8, 16];
export function coverageStep(records: number): number {
  return COVERAGE_STEPS.filter((low) => records >= low).length;
}

/** The explorer on the records of a cell of the coverage map */
export function cellAddress(f: StatisticsFilters, material: string, c: CoverageColumn, cell: CoverageCell, properties: PropertyInfo[]): string {
  const filters: Filters = everything(c.property, properties);
  if (cell.law !== null) filters.law = cell.law;
  Object.assign(filters, { materials: [material], isotopes: c.isotope ? [c.isotope] : f.isotopes, years: f.years, main: f.main });
  return format(filters, properties);
}

/** Records of each material the menus offer, under the other filters */
export function materialMenus(entries: Entry[], f: StatisticsFilters, site: SiteData) {
  const n = new Map<string, number>();
  for (const e of entries) if (counted(e, f, 'materials')) n.set(e.record.material, (n.get(e.record.material) ?? 0) + 1);
  return site.material_groups.map((group) => {
    const members = Object.entries(site.materials)
      .filter(([, m]) => m.group === group)
      .map(([id, m]) => ({ id, name: m.name, n: n.get(id) ?? 0 }))
      .sort((a, b) => b.n - a.n || a.name.localeCompare(b.name));
    return { group, members, chosen: members.filter((m) => f.materials.includes(m.id)).length };
  });
}

/** The size of each release, then of main when the site has it: records,
 * materials and sources, each in its own chart since their scales differ */
export function sizes(site: SiteData): { title: string; bars: Bars }[] {
  const versions: [string, Counts][] = site.versions.map((v) => [v.version, v.counts]);
  if (site.dev?.counts) versions.push(['main (not released)', site.dev.counts]);
  // a site built without a release shows the development build
  if (!versions.length) versions.push([site.shown.version, site.shown.counts]);
  const chart = (title: string, of: (c: Counts) => number) => ({
    title,
    bars: {
      categories: versions.map(([v]) => v),
      unit: 'items' as const,
      series: [{ name: title, colour: ACCENT, values: versions.map(([, c]) => of(c)) }]
    }
  });
  return [chart('Records', (c) => c.records), chart('Materials', (c) => c.materials), chart('Sources', (c) => c.sources)];
}

/** The explorer showing the same records, when one property is chosen. Of a
 * property with two laws, the law of most records counted. */
export function explorerAddress(entries: Entry[], f: StatisticsFilters, properties: PropertyInfo[]): string | null {
  if (!f.property) return null;
  const filters: Filters = everything(f.property, properties);
  const laws = new Map<string, number>();
  for (const e of entries) {
    if (counted(e, f)) laws.set(String(e.record.law ?? null), (laws.get(String(e.record.law ?? null)) ?? 0) + 1);
  }
  const info = properties.find((p) => p.id === f.property);
  const law = info?.laws
    .filter((l) => laws.has(String(l.id)))
    .sort((a, b) => laws.get(String(b.id))! - laws.get(String(a.id))!)[0];
  if (law) filters.law = law.id;
  Object.assign(filters, { materials: f.materials, isotopes: f.isotopes, years: f.years, main: f.main });
  return format(filters, properties);
}
