import { readFileSync } from 'node:fs';
import { describe, expect, test } from 'vitest';
import { entries as toEntries } from '#lib/data/entries.ts';
import type { Database, SiteData, Source } from '#lib/data/types.ts';
import { parse } from '#lib/filters.ts';
import {
  cellAddress,
  count,
  coverage,
  coverageStep,
  decade,
  explorerAddress,
  formatStatistics,
  nothingChosen,
  parseStatistics,
  sizes,
  statistics,
  venue,
  type Bars,
  type StatisticsFilters
} from '#lib/statistics.ts';

const site = process.env.HTM_SITE ?? '../_site';
const read = <T>(path: string): T => JSON.parse(readFileSync(`${site}/${path}`, 'utf-8'));
const data = read<SiteData>('data/dashboard.json');
const db = read<Database>('htm-data.json');
const all = toEntries(db, data);

const view = (address: string) => parseStatistics(new URL(address, 'https://example.org/').search, data.properties);
const sum = (values: number[]) => values.reduce((a, b) => a + b, 0);
const column = (bars: Bars, name: string) => bars.series.map((s) => s.values[bars.categories.indexOf(name)] ?? 0);

describe('addresses', () => {
  const views: [string, Partial<StatisticsFilters>][] = [
    ['', {}],
    ['?property=diffusivity', { property: 'diffusivity' }],
    ['?material=tungsten,nickel&isotope=T', { materials: ['tungsten', 'nickel'], isotopes: ['T'] }],
    ['?year=1990-2010', { years: [1990, 2010] }],
    ['?year=1969', { years: [1969, 1969] }],
    ['?db=main&by=decade&split=material', { main: true, decades: true, split: 'material' }],
    ['?coverage=isotope', { coverIsotopes: true }]
  ];
  test.each(views)('"%s" is read and written back', (address, expected) => {
    expect(view(address)).toEqual({ ...nothingChosen(), ...expected });
    expect(formatStatistics(view(address))).toBe(address);
  });

  test('what it does not know falls back to the default', () => {
    expect(view('?property=colour&split=author&by=century')).toEqual(nothingChosen());
  });

  test('an address of the explorer gives the same selection', () => {
    const address = '?property=diffusivity&material=tungsten&isotope=H,D&year=1990-';
    const explorer = parse(address, '', data.properties);
    const here = view(address);
    expect([here.property, here.materials, here.isotopes, here.years]).toEqual([
      explorer.property,
      explorer.materials,
      explorer.isotopes,
      explorer.years
    ]);
  });
});

test('the venue is the journal of an article, or the kind of source', () => {
  const source = (type: Source['type'], journal?: string) => ({ key: 'k', type, title: 't', year: 2000, journal }) as Source;
  expect(venue(source('article', 'Journal of Nuclear Materials'))).toBe('Journal of Nuclear Materials');
  expect(venue(source('article'))).toBe('Journal not given');
  expect(venue(source('thesis', 'Politecnico di Torino'))).toBe('Theses');
  expect(venue(source('report'))).toBe('Reports');
  expect(venue(source('chapter', 'Comprehensive Nuclear Materials'))).toBe(venue(source('book')));
});

test('decades', () => {
  expect([1969, 1970, 2026].map(decade)).toEqual(['1960s', '1970s', '2020s']);
});

describe('counts of the whole database', () => {
  const whole = statistics(all, nothingChosen(), data);

  test('the totals agree with the database', () => {
    expect(whole.totals.records).toBe(db.records.length);
    expect(whole.totals.papers).toBe(new Set(db.records.map((r) => r.source.key)).size);
    expect(whole.totals.materials).toBe(new Set(db.records.map((r) => r.material)).size);
  });

  test('every record is in one property, one kind of material and one isotope', () => {
    for (const bars of [whole.property, whole.group, whole.isotope]) expect(sum(bars.series[0]!.values)).toBe(db.records.length);
  });

  test('a paper counts once per year and per journal', () => {
    expect(sum(whole.years.series[0]!.values)).toBe(whole.totals.papers);
    expect(sum(whole.venues.series[0]!.values)).toBe(whole.totals.papers);
    const decades = statistics(all, { ...nothingChosen(), decades: true }, data).years;
    expect(sum(decades.series[0]!.values)).toBe(whole.totals.papers);
    expect(decades.categories.every((c) => /^\d{3}0s$/.test(c))).toBe(true);
  });

  test('twelve journals, then the others together', () => {
    expect(whole.venues.categories).toHaveLength(13);
    expect(whole.venues.categories.at(-1)).toMatch(/^\d+ other venues$/);
    expect(whole.venues.categories[0]).toBe('Journal of Nuclear Materials');
  });

  test('records against papers', () => {
    const byPaper = count(all, () => 'all', 'papers').get('')!.get('all');
    const byRecord = count(all, () => 'all', 'records').get('')!.get('all');
    expect([byRecord, byPaper]).toEqual([db.records.length, new Set(db.records.map((r) => r.source.key)).size]);
  });
});

describe('a selection', () => {
  const f = view('?material=tungsten,nickel&isotope=T&split=material');
  const chosen = statistics(all, f, data);
  const records = db.records.filter((r) => ['tungsten', 'nickel'].includes(r.material) && r.isotope === 'T');

  test('counts only its records', () => {
    expect(records.length).toBeGreaterThan(0);
    expect(chosen.totals.records).toBe(records.length);
    expect(sum(chosen.property.series[0]!.values)).toBe(records.length);
  });

  test('is split into the materials chosen, in their colours in the explorer', () => {
    expect(chosen.years.series.map((s) => s.name)).toEqual(['Tungsten', 'Nickel']);
    expect(chosen.years.series.map((s) => s.colour)).toEqual(['var(--series-1)', 'var(--series-2)']);
  });

  test('keeps its axes and its series while the other filters change, so that bars can move', () => {
    const narrower = statistics(all, { ...f, isotopes: ['H'], property: 'diffusivity' }, data);
    for (const chart of ['years', 'group', 'property', 'isotope'] as const) {
      expect(narrower[chart].categories, chart).toEqual(chosen[chart].categories);
      expect(narrower[chart].series.map((s) => s.name), chart).toEqual(chosen[chart].series.map((s) => s.name));
    }
    const first = Math.min(...db.records.map((r) => db.sources.find((s) => s.key === r.source.key)!.year));
    expect(chosen.years.categories[0]).toBe(String(first));
  });

  test('a paper counts once in each series it covers', () => {
    const unsplit = statistics(all, { ...f, split: 'none' }, data);
    for (const year of unsplit.years.categories) {
      const parts = column(chosen.years, year);
      const total = column(unsplit.years, year)[0]!;
      expect(sum(parts)).toBeGreaterThanOrEqual(total);
      expect(Math.max(0, ...parts)).toBeLessThanOrEqual(total);
    }
  });

  test('split by isotope or property, every paper is still counted', () => {
    for (const split of ['isotope', 'property'] as const) {
      const split_ = statistics(all, { ...nothingChosen(), split }, data);
      expect(sum(split_.venues.series.flatMap((s) => s.values))).toBeGreaterThanOrEqual(split_.totals.papers);
    }
  });

  test('without materials chosen, the split keeps eight and puts the rest together', () => {
    const split = statistics(all, { ...nothingChosen(), split: 'material' }, data).years.series;
    expect(split).toHaveLength(9);
    expect(split.at(-1)).toMatchObject({ name: 'Other materials', colour: 'var(--series-0)' });
  });

  test('is shown in the explorer when one property is chosen', () => {
    expect(explorerAddress(all, f, data.properties)).toBeNull();
    const address = explorerAddress(all, { ...f, property: 'solubility' }, data.properties)!;
    expect(address).toMatch(/^\?property=solubility(&law=\w+)?&material=tungsten,nickel&isotope=T$/);
  });
});

test('the size of each version, one chart per quantity', () => {
  const charts = sizes(data);
  expect(charts.map((c) => c.title)).toEqual(['Records', 'Materials', 'Sources']);
  for (const { bars } of charts) {
    expect(bars.categories.length).toBeGreaterThan(0);
    expect(bars.series).toHaveLength(1);
    expect(bars.series[0]!.values).toHaveLength(bars.categories.length);
  }
  expect(charts[0]!.bars.series[0]!.values.at(data.dev ? -2 : -1)).toBe(data.shown.counts.records);
});

describe('the coverage map', () => {
  const cells = (c: ReturnType<typeof coverage>) => c.groups.flatMap((g) => g.rows);
  test('one column per property, or per property and isotope chosen', () => {
    expect(coverage(all, nothingChosen(), data).columns).toHaveLength(data.properties.length);
    expect(coverage(all, view('?coverage=isotope'), data).columns).toHaveLength(3 * data.properties.length);
    expect(coverage(all, view('?coverage=isotope&isotope=H,T'), data).columns.map((c) => c.isotope)).toEqual(
      data.properties.flatMap(() => ['H', 'T'])
    );
  });
  test('every record is in one cell, whatever the columns', () => {
    for (const address of ['', '?coverage=isotope']) {
      const rows = cells(coverage(all, view(address), data));
      expect(sum(rows.map((r) => r.records))).toBe(all.length);
      for (const r of rows) expect(sum(r.cells.map((c) => c.records))).toBe(r.records);
      const tungsten = rows.find((r) => r.material === 'tungsten')!;
      expect(tungsten.records).toBe(all.filter((e) => e.record.material === 'tungsten').length);
    }
  });
  test('a cell counts the records of its material, property and isotope', () => {
    const map = coverage(all, view('?coverage=isotope'), data);
    const k = map.columns.findIndex((c) => c.property === 'diffusivity' && c.isotope === 'T');
    const row = cells(map).find((r) => r.material === 'tungsten')!;
    expect(row.cells[k]!.records).toBe(all.filter((e) => e.record.material === 'tungsten' && e.record.property === 'diffusivity' && e.record.isotope === 'T').length);
  });
  test('materials by kind, those with most records first; only those with records', () => {
    const map = coverage(all, nothingChosen(), data);
    expect(map.groups.map((g) => g.group)).toEqual(data.material_groups.filter((g) => map.groups.some((m) => m.group === g)));
    for (const { rows } of map.groups) {
      expect(rows.map((r) => r.records)).toEqual([...rows.map((r) => r.records)].sort((a, b) => b - a));
      for (const r of rows) expect(r.records).toBeGreaterThan(0);
    }
  });
  test('the other filters apply, the property does not', () => {
    const f = view('?property=solubility&material=tungsten,nickel&isotope=T&year=1990-');
    const rows = cells(coverage(all, f, data));
    expect(rows.map((r) => r.material).sort()).toEqual(['nickel', 'tungsten'].filter((m) => all.some((e) => e.record.material === m && e.record.isotope === 'T' && e.source.year >= 1990)));
    const expected = all.filter((e) => ['tungsten', 'nickel'].includes(e.record.material) && e.record.isotope === 'T' && e.source.year >= 1990);
    expect(sum(rows.map((r) => r.records))).toBe(expected.length);
    expect(new Set(expected.map((e) => e.record.property)).size).toBeGreaterThan(1);
  });
  test('steps of colour', () => {
    expect([0, 1, 2, 3, 4, 7, 8, 15, 16, 200].map(coverageStep)).toEqual([0, 1, 2, 2, 3, 3, 4, 4, 5, 5]);
  });
  test('a cell opens its records in the explorer', () => {
    const f = view('?coverage=isotope&year=1990-2010&db=main');
    const map = coverage(all, f, data);
    const k = map.columns.findIndex((c) => c.property === 'diffusivity' && c.isotope === 'D');
    const row = cells(map).find((r) => r.material === 'tungsten')!;
    const shown = parse(cellAddress(f, 'tungsten', map.columns[k]!, row.cells[k]!, data.properties), '', data.properties);
    expect(shown).toMatchObject({ property: 'diffusivity', materials: ['tungsten'], isotopes: ['D'], years: [1990, 2010], main: true });
  });
  test('of a property with two laws, the law of most of its records', () => {
    const two = data.properties.find((p) => p.laws.length > 1)!;
    const map = coverage(all, nothingChosen(), data);
    const k = map.columns.findIndex((c) => c.property === two.id);
    for (const row of cells(map)) {
      const cell = row.cells[k]!;
      if (!cell.records) continue;
      const laws = all.filter((e) => e.record.material === row.material && e.record.property === two.id).map((e) => e.record.law ?? null);
      const most = Math.max(...two.laws.map((l) => laws.filter((x) => x === l.id).length));
      expect(laws.filter((x) => x === cell.law).length).toBe(most);
    }
  });
});
