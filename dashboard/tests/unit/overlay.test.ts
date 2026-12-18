import { describe, expect, test } from 'vitest';
import { points, readTable, type Dataset } from '#lib/overlay.ts';
import { extent, layers, MARKERS } from '#lib/plot.ts';

describe('reading a table', () => {
  test('commas, with a header and comments', () => {
    const t = readTable('# from my thesis\nT (K),D (m2/s)\n600,1.2e-9\n700,3.4E-9\n');
    expect(t.rows).toEqual([
      [600, 1.2e-9],
      [700, 3.4e-9]
    ]);
    expect(t.skipped).toEqual([{ line: 2, text: 'T (K),D (m2/s)' }]);
  });
  test('tabs and semicolons, with decimal commas', () => {
    expect(readTable('T\tD\n600\t1,2e-9\n').rows).toEqual([[600, 1.2e-9]]);
    expect(readTable('T;D\r\n600,5;1,2e-9\r\n').rows).toEqual([[600.5, 1.2e-9]]);
  });
  test('spaces, and more than two columns', () => {
    expect(readTable('  600   1.2e-9  0.1\n700 3.4e-9 0.2').rows).toEqual([
      [600, 1.2e-9, 0.1],
      [700, 3.4e-9, 0.2]
    ]);
  });
  test('a row that is not numbers, or not as wide as the others, is left out and said', () => {
    const t = readTable('600,1e-9\n650,n/a\n700,2e-9,5\n800,3e-9');
    expect(t.rows).toEqual([
      [600, 1e-9],
      [800, 3e-9]
    ]);
    expect(t.skipped.map((s) => s.line)).toEqual([2, 3]);
  });
  test('quoted cells', () => {
    expect(readTable('"600","1e-9"').rows).toEqual([[600, 1e-9]]);
  });
});

describe('points in the units of the database', () => {
  const table = readTable('500,2\n1,3\n-10,4\n600,0');
  test('kelvin, and a factor for the value', () => {
    const p = points(table, { columns: [0, 1], temperature: 'K', factor: 1e-4 });
    expect(p.T).toEqual([500, 1]);
    expect(p.y[0]).toBeCloseTo(2e-4, 15);
    expect(p.y[1]).toBeCloseTo(3e-4, 15);
    expect(p.dropped).toBe(2); // a negative temperature, a zero value
  });
  test('degrees Celsius and 1000/T', () => {
    expect(points(readTable('100,1'), { columns: [0, 1], temperature: 'C', factor: 1 }).T).toEqual([373.15]);
    expect(points(readTable('2,1'), { columns: [0, 1], temperature: 'inverse', factor: 1 }).T).toEqual([500]);
  });
  test('the columns chosen', () => {
    const p = points(readTable('1,600,5e-9'), { columns: [1, 2], temperature: 'K', factor: 1 });
    expect([p.T, p.y]).toEqual([[600], [5e-9]]);
  });
});

describe('on the plot', () => {
  const d = (id: string, T: number[], y: number[]): Dataset => ({ id, name: id, property: 'diffusivity', law: null, T, y });
  const own = [d('a', [500, 1000], [1e-9, 1e-7]), d('b', [400], [1e-12])];
  const options = { inverse: true, showPoints: true, focus: null, mean: null, spread: [], unit: 'm²/s', own };
  test('each dataset has its marker and answers the pointer', () => {
    const l = layers([], new Map(), options);
    expect(l.own.map((o) => [o.id, o.marker])).toEqual([
      ['a', 0],
      ['b', 1]
    ]);
    expect(l.own[0]!.x).toEqual([2, 1]);
    expect(l.targets).toHaveLength(3);
    expect(l.targets[2]!.hover).toEqual({ title: 'b', lines: ['Your data', '400 K: 1.00 × 10⁻¹² m²/s'] });
  });
  test('the axes take them in', () => {
    const e = extent(layers([], new Map(), options))!;
    expect(e.x[0]).toBeLessThan(1);
    expect(e.x[1]).toBeGreaterThan(2.5);
    expect(e.y[0]).toBeLessThan(1e-12);
  });
  test('markers come back after the last', () => {
    const many = Array.from({ length: MARKERS + 1 }, (_, i) => d(`d${i}`, [500], [1]));
    expect(layers([], new Map(), { ...options, own: many }).own.at(-1)!.marker).toBe(0);
  });
});
