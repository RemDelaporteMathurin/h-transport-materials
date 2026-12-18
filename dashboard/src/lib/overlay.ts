// A reader's own data, drawn over the records: read from a pasted table or a
// file, in the browser only. Nothing is sent anywhere.
import { mean, valueAt } from './arrhenius.ts';
import type { Entry } from './data/entries.ts';
import type { Law, Property } from './data/types.ts';

export type TemperatureUnit = 'K' | 'C' | 'inverse';
export const TEMPERATURE_UNITS: { id: TemperatureUnit; label: string }[] = [
  { id: 'K', label: 'K' },
  { id: 'C', label: '°C' },
  { id: 'inverse', label: '1000/T (K⁻¹)' }
];

/** Points of a reader, in K and in the unit of the database */
export interface Dataset {
  id: string;
  name: string;
  property: Property;
  law: Law;
  T: number[];
  y: number[];
}

export interface Table {
  /** the rows made of numbers only, as many columns each as the first */
  rows: number[][];
  /** lines left out: a header, or a row that is not numbers */
  skipped: { line: number; text: string }[];
}

/** Splits a line on its separator: tab, semicolon, comma, or spaces */
function separatorOf(line: string): RegExp {
  if (line.includes('\t')) return /\t/;
  if (line.includes(';')) return /;/;
  if (line.includes(',')) return /,/;
  return /\s+/;
}

const NUMBER = /^[+-]?(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?$/;

/** Reads a table of numbers. Lines starting with # are comments. A decimal
 * comma is read when the separator is not a comma. */
export function readTable(text: string): Table {
  const lines = text.split(/\r?\n/);
  const first = lines.find((l) => l.trim() && !l.trim().startsWith('#')) ?? '';
  // the separator of the first data line: the header may differ (quoted names)
  const data = lines.filter((l) => l.trim() && !l.trim().startsWith('#'));
  const sample = data.find((l) => l.split(separatorOf(l)).every((c) => NUMBER.test(c.trim().replace(',', '.')))) ?? first;
  const separator = separatorOf(sample.trim());
  const decimalComma = !separator.test(',');
  const table: Table = { rows: [], skipped: [] };
  let width = 0;
  for (const [i, raw] of lines.entries()) {
    const line = raw.trim();
    if (!line || line.startsWith('#')) continue;
    const cells = line.split(separator).map((c) => c.trim().replace(/^"(.*)"$/, '$1'));
    const numbers = cells.map((c) => (decimalComma ? c.replace(',', '.') : c));
    if (!numbers.every((c) => NUMBER.test(c)) || (width && numbers.length !== width)) {
      table.skipped.push({ line: i + 1, text: raw });
      continue;
    }
    width ||= numbers.length;
    table.rows.push(numbers.map(Number));
  }
  return table;
}

export interface Reading {
  /** columns of the table: the temperature and the value */
  columns: [number, number];
  temperature: TemperatureUnit;
  /** times a value gives the unit of the database (input_units of the law) */
  factor: number;
}

/** The points of a table in K and in the unit of the database. Rows that
 * cannot be drawn (zero or negative) are counted, not drawn. */
export function points(table: Table, reading: Reading): { T: number[]; y: number[]; dropped: number } {
  const [tc, yc] = reading.columns;
  const out = { T: [] as number[], y: [] as number[], dropped: 0 };
  for (const row of table.rows) {
    const t = row[tc];
    const v = row[yc];
    if (t === undefined || v === undefined) continue;
    const T = reading.temperature === 'K' ? t : reading.temperature === 'C' ? t + 273.15 : 1000 / t;
    const y = v * reading.factor;
    if (!(T > 0) || !(y > 0) || !Number.isFinite(T) || !Number.isFinite(y)) {
      out.dropped++;
      continue;
    }
    out.T.push(T);
    out.y.push(y);
  }
  return out;
}

/** Standard deviation of ln(value) in the sample data: a factor of about 1.35 */
const SCATTER = 0.3;

/** A normal deviate (Box-Muller) from a uniform generator */
function normal(random: () => number): number {
  return Math.sqrt(-2 * Math.log(1 - random())) * Math.cos(2 * Math.PI * random());
}

/** A table to try the dialog with, saying that it is invented: random values
 * around the mean law of the records shown (the law itself when there is one),
 * at random temperatures where most of them were measured. New values at each call. */
export function sample(shown: Entry[], random: () => number = Math.random): string | null {
  const laws = shown.filter((r) => r.range && r.range[0] < r.range[1] && r.preExp > 0);
  if (!laws.length) return null;
  const law = mean(laws) ?? { ...laws[0]!, range: laws[0]!.range!, n: 1 };
  // where most records are: from the median of their lowest temperatures to
  // the median of their highest, or all of their ranges when these cross
  const median = (v: number[]) => {
    const s = [...v].sort((a, b) => a - b);
    const m = s.length / 2;
    return s.length % 2 ? s[Math.floor(m)]! : (s[m - 1]! + s[m]!) / 2;
  };
  const middle: [number, number] = [median(laws.map((l) => l.range![0])), median(laws.map((l) => l.range![1]))];
  const [low, high] = middle[0] < middle[1] ? middle : law.range;
  const count = 6 + Math.floor(random() * 3);
  // uniform in 1/T, as the points of an Arrhenius plot
  const T = Array.from({ length: count }, () => 1 / (1 / high + random() * (1 / low - 1 / high))).sort((a, b) => a - b);
  const around = law.n > 1 ? `the mean law of the ${law.n} records shown` : `the law of ${laws[0]!.label} (${laws[0]!.material})`;
  return [
    `# Sample data: invented values scattered at random around ${around}, for a demonstration`,
    'T (K),value',
    ...T.map((t) => `${Math.round(t)},${(valueAt(law, t) * Math.exp(SCATTER * normal(random))).toPrecision(3)}`)
  ].join('\n');
}

const STORED = 'htm-own-data';
const FITTED = 'htm-own-fit';

/** Whether the fits of the datasets are drawn, for the tab of the browser */
export function restoreFitted(): boolean {
  try {
    return sessionStorage.getItem(FITTED) === 'yes';
  } catch {
    return false;
  }
}
export function keepFitted(fitted: boolean) {
  try {
    sessionStorage.setItem(FITTED, fitted ? 'yes' : 'no');
  } catch {
    // not allowed: the choice lasts until the page is left
  }
}

/** The datasets of this tab of the browser: they last as long as the tab */
export function restore(): Dataset[] {
  try {
    const stored = JSON.parse(sessionStorage.getItem(STORED) ?? '[]');
    return Array.isArray(stored) ? stored : [];
  } catch {
    return [];
  }
}
export function keep(datasets: Dataset[]) {
  try {
    sessionStorage.setItem(STORED, JSON.stringify(datasets));
  } catch {
    // full or not allowed: the data stays until the page is left
  }
}
