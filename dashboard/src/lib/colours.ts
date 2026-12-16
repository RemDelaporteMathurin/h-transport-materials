import type { Entry } from './data/entries.ts';

/** What colour means in the plot and the table */
export type Colouring = 'material' | 'isotope' | 'author' | 'year' | 'status' | 'method';

export const COLOURINGS: { id: Colouring; label: string }[] = [
  { id: 'material', label: 'Material' },
  { id: 'isotope', label: 'Isotope' },
  { id: 'author', label: 'First author' },
  { id: 'year', label: 'Publication year' },
  { id: 'status', label: 'Status' },
  { id: 'method', label: 'Method' }
];

/** Eight hues, whose order keeps neighbours apart for colour-blind readers
 * (--series-1 to --series-8 in app.css). What comes after is grey and told
 * apart by hovering and by the table. */
export const SLOTS = 8;

const series = (slot: number) => `var(--series-${slot})`;
export const GREY = series(0);

/** Gives each name a slot (1 to 8, or 0 for grey). It keeps its slot while
 * others are added or removed, so a curve never changes colour. */
export function assignSlots(names: string[], previous: Map<string, number> = new Map()): Map<string, number> {
  const slots = new Map<string, number>();
  for (const m of names) {
    const kept = previous.get(m);
    if (kept) slots.set(m, kept);
  }
  const used = new Set(slots.values());
  for (const m of names) {
    if (slots.has(m)) continue;
    let slot = 1;
    while (used.has(slot)) slot++;
    slots.set(m, slot <= SLOTS ? slot : 0);
    if (slot <= SLOTS) used.add(slot);
  }
  return slots;
}

/** One line of the legend */
export interface Group {
  label: string;
  colour: string;
  /** number of records */
  n: number;
}

/** Periods of publication: one hue, from light to dark (--year-1 to --year-6) */
const PERIODS: [number, string][] = [
  [1980, 'before 1980'],
  [1990, '1980–1989'],
  [2000, '1990–1999'],
  [2010, '2000–2009'],
  [2020, '2010–2019'],
  [Infinity, '2020 and later']
];
const FIXED: { [colouring: string]: [string, number][] } = {
  isotope: [
    ['H', 1],
    ['D', 2],
    ['T', 3]
  ],
  status: [
    ['draft', 0],
    ['verified', 1],
    ['disputed', 2]
  ]
};

function named(entry: Entry, by: 'isotope' | 'author' | 'status' | 'method'): string {
  if (by === 'isotope') return entry.record.isotope;
  if (by === 'status') return entry.status;
  if (by === 'method') return (entry.record.method ?? 'unknown').replaceAll('-', ' ');
  return entry.label.replace(/ \d+$/, '');
}

/** The groups of the records shown, for every meaning of colour but the
 * material: the materials chosen are their own legend.
 *
 * Isotopes, statuses and periods have fixed colours. Of the authors and the
 * methods, the eight with most records have one, the others are grey. */
export function groups(
  shown: Entry[],
  by: Exclude<Colouring, 'material'>,
  previous?: Map<string, number>
): { legend: Group[]; colours: Map<string, string>; slots?: Map<string, number> } {
  if (by === 'year') {
    const period = (e: Entry) => PERIODS.findIndex(([end]) => e.source.year < end);
    const colour = (k: number) => `var(--year-${k + 1})`;
    const legend = PERIODS.map(([, label], k) => ({
      label,
      colour: colour(k),
      n: shown.filter((e) => period(e) === k).length
    }));
    return { legend: legend.filter((g) => g.n), colours: new Map(shown.map((e) => [e.id, colour(period(e))])) };
  }

  const n = new Map<string, number>();
  for (const e of shown) n.set(named(e, by), (n.get(named(e, by)) ?? 0) + 1);
  const fixed = FIXED[by];
  const ranked = [...n.keys()]
    .filter((name) => name !== 'unknown')
    .sort((a, b) => n.get(b)! - n.get(a)! || a.localeCompare(b));
  const slots = fixed ? new Map(fixed) : assignSlots(ranked.slice(0, SLOTS), previous);
  const names = fixed ? fixed.map(([name]) => name) : ranked.slice(0, SLOTS);

  const legend = names.filter((m) => n.has(m)).map((m) => ({ label: m, colour: series(slots.get(m)!), n: n.get(m)! }));
  const rest = [...n].filter(([name]) => name !== 'unknown' && !names.includes(name));
  if (rest.length) legend.push({ label: `${rest.length} others`, colour: GREY, n: rest.reduce((s, [, k]) => s + k, 0) });
  if (n.has('unknown')) legend.push({ label: 'unknown', colour: GREY, n: n.get('unknown')! });
  return {
    legend,
    colours: new Map(shown.map((e) => [e.id, series(slots.get(named(e, by)) ?? 0)])),
    slots: fixed ? undefined : slots
  };
}

/** Line style means the isotope */
export const DASHES = { H: 'solid', D: 'dash', T: 'dot' } as const;
