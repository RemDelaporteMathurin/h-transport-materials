import { expect, test } from 'vitest';
import { bandFactors, spread, spreadAt, type Band } from '#lib/arrhenius.ts';
import { meaning, uncertainty } from '#lib/format.ts';
import python from './python-uncertainties.json';

// python-uncertainties.json holds what ArrheniusProperty.band and
// PropertiesGroup.spread of the Python package give for a few records
test.each(python.bands)('the band of $id agrees with Python', ({ band, at }) => {
  for (const { T, low, high } of at) {
    const factors = bandFactors(band as Band, T);
    expect(factors[0] / low).toBeCloseTo(1, 6);
    expect(factors[1] / high).toBeCloseTo(1, 6);
  }
});

const laws = python.spread.laws as { preExp: number; energy: number; range: [number, number] }[];

test.each(python.spread.at)('the spread at $T K agrees with Python', ({ T, mean, factor, n }) => {
  const at = spreadAt(laws, T);
  if (mean === null || factor === null) return expect(at).toBeNull();
  expect(at?.n).toBe(n);
  expect(at!.mean / mean).toBeCloseTo(1, 6);
  expect(at!.factor / factor).toBeCloseTo(1, 6);
});

test('the spread stops where fewer than three laws have a value', () => {
  const law = (low: number, high: number) => ({ preExp: 1, energy: 0.1, range: [low, high] as [number, number] });
  const group = [law(300, 500), law(300, 500), law(300, 900), law(700, 900), law(700, 900)];
  const pieces = spread(group);
  expect(pieces.length).toBe(2);
  expect(pieces.flat().every((s) => s.T <= 500 || s.T >= 700)).toBe(true);
  expect(spread(group.slice(0, 2))).toEqual([]);
  expect(spread([law(300, 500), law(300, 500), { preExp: 1, energy: 0, range: null }])).toEqual([]);
});

test('uncertainties as printed', () => {
  expect(uncertainty({ value: 2e-9, unit: 'atfr / Pa^0.5', kind: 'absolute' })).toBe('± 2 × 10⁻⁹ atfr / Pa⁰·⁵');
  expect(uncertainty({ value: 20, unit: 'percent', kind: 'relative' })).toBe('± 20%');
  expect(uncertainty({ value: 0.07, kind: 'relative' })).toBe('± 7%');
  expect(uncertainty({ value: 1.5, kind: 'factor' })).toBe('within a factor 1.5');
  expect(uncertainty({ value: 0.3, unit: 'dimensionless' })).toBe('± 0.3');
  expect(meaning('not_stated')).toBe('the paper does not say of what kind');
  expect(meaning(undefined)).toBe('the paper does not say of what kind'); // release 2026.2
});
