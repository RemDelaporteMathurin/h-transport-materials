// A reader's own data, drawn over the records: read from a pasted table or a
// file, in the browser only. Nothing is sent anywhere.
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

const STORED = 'htm-own-data';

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
