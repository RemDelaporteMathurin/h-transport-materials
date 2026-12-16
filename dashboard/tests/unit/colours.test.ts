import { expect, test } from 'vitest';
import { mean } from '#lib/arrhenius.ts';
import { groups } from '#lib/colours.ts';
import { issueForm, newRecord } from '#lib/contribute.ts';
import type { Entry } from '#lib/data/entries.ts';
import type { PropertyInfo } from '#lib/data/types.ts';
import { everything } from '#lib/filters.ts';
import python from './python-mean.json';

let n = 0;
const entry = (author: string, year = 2000, over: { isotope?: string; status?: string; method?: string } = {}) =>
  ({
    id: `htm:${n++}`,
    label: `${author} ${year}`,
    status: over.status ?? 'draft',
    source: { year },
    record: { isotope: over.isotope ?? 'H', method: over.method ?? 'unknown' }
  }) as unknown as Entry;

test('the mean is the one of the Python package', () => {
  const m = mean(python.laws as Parameters<typeof mean>[0])!;
  expect(m.preExp / python.mean.preExp).toBeCloseTo(1, 10);
  expect(m.energy).toBeCloseTo(python.mean.energy, 10);
  expect(m.range).toEqual([573.15, 2400]);
  expect(mean(python.laws.slice(0, 1) as Parameters<typeof mean>[0])).toBeNull();
});

test('the eight authors with most records have a colour, the others are grey', () => {
  const shown = [...'abcdefghij'].flatMap((a, k) => Array.from({ length: 12 - k }, () => entry(a)));
  const { legend, colours } = groups(shown, 'author');
  expect(legend.map((g) => g.label)).toEqual([...'abcdefgh', '2 others']);
  expect(new Set(legend.map((g) => g.colour)).size).toBe(9);
  expect(legend.at(-1)).toEqual({ label: '2 others', colour: 'var(--series-0)', n: 7 });
  expect(colours.size).toBe(shown.length);
});

test('an author keeps the same colour when the records shown change', () => {
  const [a, b, c] = [entry('a'), entry('b'), entry('c')];
  const first = groups([a!, b!, c!], 'author');
  const then = groups([b!, c!], 'author', first.slots);
  expect(then.colours.get(b!.id)).toBe(first.colours.get(b!.id));
  expect(then.colours.get(c!.id)).toBe(first.colours.get(c!.id));
});

test('periods, isotopes and statuses have fixed colours, in order', () => {
  const shown = [entry('a', 2024, { isotope: 'T' }), entry('b', 1979), entry('c', 1980, { status: 'verified' })];
  expect(groups(shown, 'year').legend).toEqual([
    { label: 'before 1980', colour: 'var(--year-1)', n: 1 },
    { label: '1980–1989', colour: 'var(--year-2)', n: 1 },
    { label: '2020 and later', colour: 'var(--year-6)', n: 1 }
  ]);
  expect(groups(shown, 'isotope').legend.map((g) => [g.label, g.colour])).toEqual([
    ['H', 'var(--series-1)'],
    ['T', 'var(--series-3)']
  ]);
  expect(groups(shown, 'status').legend.map((g) => g.label)).toEqual(['draft', 'verified']);
});

test('an unknown method is grey, whatever the number of records', () => {
  const { legend } = groups([entry('a'), entry('b'), entry('c', 2000, { method: 'time-lag' })], 'method');
  expect(legend).toEqual([
    { label: 'time lag', colour: 'var(--series-1)', n: 1 },
    { label: 'unknown', colour: 'var(--series-0)', n: 2 }
  ]);
});

test('the issue forms start with what is known', () => {
  const property = {
    id: 'solubility',
    form_label: 'Solubility',
    laws: [{ id: 'sieverts', form_label: "Sieverts' law (pressure^0.5)" }]
  } as unknown as PropertyInfo;
  const filters = { ...everything('solubility', [property]), materials: ['tungsten'] };
  const url = new URL(newRecord('https://example.org/htm', filters, property));
  expect(Object.fromEntries(url.searchParams)).toEqual({
    template: 'new-record.yml',
    title: 'New record: ',
    property: 'Solubility',
    law: "Sieverts' law (pressure^0.5)",
    material: 'tungsten'
  });
  expect(issueForm('r', 't', 'a & b', { x: null, y: '' })).toBe('r/issues/new?template=t&title=a%20%26%20b');
});
