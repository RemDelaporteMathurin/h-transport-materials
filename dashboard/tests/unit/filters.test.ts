import { describe, expect, test } from 'vitest';
import type { Entry } from '#lib/data/entries.ts';
import type { PropertyInfo } from '#lib/data/types.ts';
import { everything, format, matches, parse, reveal, type Filters } from '#lib/filters.ts';

const law = (id: 'sieverts' | 'henry' | null) => ({ id, label: id, unit: '', form_label: '' });
const properties = [
  { id: 'diffusivity', laws: [law(null)] },
  { id: 'solubility', laws: [law('sieverts'), law('henry')] }
] as unknown as PropertyInfo[];
const read = (address: string) => {
  const url = new URL(address, 'https://example.org/');
  return parse(url.search, url.hash, properties);
};
const all = everything('diffusivity', properties);

describe('addresses', () => {
  const views: [string, Partial<Filters>][] = [
    ['?property=diffusivity', {}],
    ['?property=diffusivity&material=tungsten,316l_steel&isotope=H', { materials: ['tungsten', '316l_steel'], isotopes: ['H'] }],
    ['?property=solubility&law=henry', { property: 'solubility', law: 'henry' }],
    ['?property=diffusivity&status=verified,disputed', { statuses: ['verified', 'disputed'] }],
    ['?property=diffusivity&year=1990-2010', { years: [1990, 2010] }],
    ['?property=diffusivity&year=1990-', { years: [1990, null] }],
    ['?property=diffusivity&year=-2010', { years: [null, 2010] }],
    ['?property=diffusivity&year=1969', { years: [1969, 1969] }],
    ['?property=diffusivity&x=T&points=no&db=main', { inverse: false, points: false, main: true }],
    ['?property=diffusivity#htm:W-D-H-frauenfelder1969', { record: 'htm:W-D-H-frauenfelder1969' }]
  ];
  test.each(views)('%s is read and written back', (address, expected) => {
    expect(read(address)).toEqual({ ...all, ...expected });
    expect(format(read(address), properties)).toBe(address);
  });

  test('addresses of the former explorer still work', () => {
    expect(read('?status=verified')).toEqual({ ...all, statuses: ['verified'] });
    expect(read('?db=main')).toEqual({ ...all, main: true });
    expect(read('#htm:W-D-H-frauenfelder1969').record).toBe('htm:W-D-H-frauenfelder1969');
    expect(read('#htm%3AW-D-H-frauenfelder1969').record).toBe('htm:W-D-H-frauenfelder1969');
  });

  test('a solubility without its law is a Sieverts one', () => {
    expect(read('?property=solubility').law).toBe('sieverts');
    expect(format(read('?property=solubility'), properties)).toBe('?property=solubility&law=sieverts');
  });

  test('values that mean nothing are ignored', () => {
    expect(read('?property=colour&law=henry&isotope=X&year=soon&x=2&status=,&material=#%E0%A4%A')).toEqual(all);
  });

  test('an unknown material or status shows nothing rather than everything', () => {
    expect(read('?material=unobtainium').materials).toEqual(['unobtainium']);
    expect(read('?status=golden').statuses).toEqual(['golden']);
  });
});

const entry = (over: { isotope?: string; material?: string; status?: string; year?: number; property?: string; law?: string } = {}) =>
  ({
    id: 'htm:W-D-H-a1980',
    record: {
      property: over.property ?? 'diffusivity',
      law: over.law ?? null,
      isotope: over.isotope ?? 'H',
      material: over.material ?? 'tungsten'
    },
    status: over.status ?? 'draft',
    source: { year: over.year ?? 1980 }
  }) as unknown as Entry;

describe('records shown', () => {
  test('years are included at both ends', () => {
    const f: Filters = { ...all, years: [1980, 1990] };
    expect([1979, 1980, 1990, 1991].map((year) => matches(entry({ year }), f))).toEqual([false, true, true, false]);
  });

  test('each choice restricts', () => {
    expect(matches(entry(), { ...all, materials: ['iron'] })).toBe(false);
    expect(matches(entry(), { ...all, materials: ['iron'] }, 'materials')).toBe(true);
    expect(matches(entry(), { ...all, statuses: ['verified'] })).toBe(false);
    expect(matches(entry(), { ...all, statuses: ['verified'] }, 'statuses')).toBe(true);
    expect(matches(entry({ isotope: 'T' }), { ...all, isotopes: ['H'] })).toBe(false);
    expect(matches(entry({ property: 'solubility', law: 'henry' }), everything('solubility', properties))).toBe(false);
  });

  test('a record is revealed whatever the filters, and the rest of the view is kept', () => {
    const narrow: Filters = {
      ...all,
      materials: ['iron'],
      isotopes: ['D'],
      statuses: ['verified'],
      years: [2000, 2010],
      inverse: false
    };
    const e = entry({ property: 'solubility', law: 'henry', isotope: 'H' });
    const view = reveal(narrow, e);
    expect(matches(e, view)).toBe(true);
    expect(view).toMatchObject({
      materials: ['iron', 'tungsten'],
      isotopes: ['H', 'D'],
      years: [1980, 2010],
      inverse: false,
      record: e.id
    });
    expect(reveal(all, entry()).materials).toEqual([]);
  });
});
