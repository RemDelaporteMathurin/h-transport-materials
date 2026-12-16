import { expect, test } from 'vitest';
import { curve, valueAt } from '#lib/arrhenius.ts';
import { assignSlots } from '#lib/colours.ts';
import { energy, exact, number, range, unit } from '#lib/format.ts';
import python from './python-values.json';

// python-values.json holds laws and their values computed by the Python package
test.each(python)('$preExp, $energy eV at $T K agrees with Python', ({ preExp, energy, T, value }) => {
  expect(valueAt({ preExp, energy }, T) / value).toBeCloseTo(1, 6);
});

test('a curve spans exactly its range', () => {
  const law = { preExp: 2, energy: 0.5 };
  const { T, y } = curve(law, [300, 1200], 10);
  expect(T.length).toBe(10);
  expect([T[0], T[9]]).toEqual([300, 1200]);
  expect(y[9]).toBe(valueAt(law, 1200));
  expect(curve(law, [500, 500]).T).toEqual([500]);
});

test('a material keeps its colour when others come and go', () => {
  const first = assignSlots(['tungsten', 'iron', 'copper']);
  expect([...first.values()]).toEqual([1, 2, 3]);
  const without = assignSlots(['tungsten', 'copper'], first);
  expect(without.get('copper')).toBe(3);
  const back = assignSlots(['tungsten', 'copper', 'nickel'], without);
  expect(back.get('nickel')).toBe(2);
});

test('materials past the eighth are grey', () => {
  const slots = assignSlots([...'abcdefghij']);
  expect(slots.get('h')).toBe(8);
  expect([slots.get('i'), slots.get('j')]).toEqual([0, 0]);
});

test('numbers', () => {
  expect(number(4.1e-7)).toBe('4.10 × 10⁻⁷');
  expect(number(1.87e24)).toBe('1.87 × 10²⁴');
  expect(number(0.0123)).toBe('0.0123');
  expect(number(9.999)).toBe('10.0');
  expect(number(1234)).toBe('1230');
  expect(number(0)).toBe('0');
  expect(energy(-0.0633)).toBe('−0.063');
  expect(range([1100, 2400])).toBe('1100–2400');
  expect(range([723.15, 723.15])).toBe('723');
  expect(range(null)).toBe('not given');
});

test('reported values keep their digits, and units are printed', () => {
  expect(exact(1.02e-6)).toBe('1.02 × 10⁻⁶');
  expect(exact(9000)).toBe('9000');
  expect(exact(0.0041)).toBe('0.0041');
  expect(exact(1.87654e24)).toBe('1.87654 × 10²⁴');
  expect(exact(-965)).toBe('−965');
  expect(unit('cm**2 * s**-1')).toBe('cm² s⁻¹');
  expect(unit('mol * m**-1 * s**-1 * MPa**-0.5')).toBe('mol m⁻¹ s⁻¹ MPa⁻⁰·⁵');
  expect(unit('m^2/s')).toBe('m²/s');
  expect(unit('degC')).toBe('°C');
});
