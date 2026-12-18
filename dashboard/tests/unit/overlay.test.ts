import { readFileSync } from 'node:fs';
import { describe, expect, test } from 'vitest';
import { fit, K_B, mean, valueAt } from '#lib/arrhenius.ts';
import { entries as toEntries } from '#lib/data/entries.ts';
import type { Database, SiteData } from '#lib/data/types.ts';
import { points, readTable, sample, type Dataset } from '#lib/overlay.ts';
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

const site = process.env.HTM_SITE ?? '../_site';
const read = <T>(path: string): T => JSON.parse(readFileSync(`${site}/${path}`, 'utf-8'));
const all = toEntries(read<Database>('htm-data.json'), read<SiteData>('data/dashboard.json'));

describe('the Arrhenius fit', () => {
  test('finds the law of exact points', () => {
    const law = { preExp: 4.1e-7, energy: 0.39 };
    const T = [600, 800, 1000, 1200];
    const f = fit(T, T.map((t) => law.preExp * Math.exp(-law.energy / (K_B * t))))!;
    expect(f.preExp / law.preExp).toBeCloseTo(1, 12);
    expect(f.energy).toBeCloseTo(law.energy, 12);
    expect([f.range, f.n]).toEqual([[600, 1200], 4]);
  });
  test('needs two temperatures', () => {
    expect(fit([600], [1e-9])).toBeNull();
    expect(fit([600, 600], [1e-9, 2e-9])).toBeNull();
  });
  test('gives what the Python package gives for the points of every record HTM fitted', () => {
    const fitted = all.filter((e) => e.record.normalized.selected === 'htm_refit' && e.points);
    expect(fitted.length).toBeGreaterThan(20);
    for (const e of fitted) {
      const f = fit(e.points!.T, e.points!.y)!;
      expect(f.preExp / e.preExp, e.id).toBeCloseTo(1, 8);
      expect(f.energy, e.id).toBeCloseTo(e.energy, 9);
    }
  });
});

describe('sample data', () => {
  const withRange = all.filter((r) => r.record.property === 'diffusivity' && r.range && r.range[0] < r.range[1]);
  const counts = new Map<string, number>();
  for (const r of withRange) counts.set(r.material, (counts.get(r.material) ?? 0) + 1);
  const most = [...counts].sort((a, b) => b[1] - a[1])[0]![0];
  const diffusivities = withRange.filter((r) => r.material === most);
  const law = mean(diffusivities)!;
  const read = (text: string) => points(readTable(text), { columns: [0, 1], temperature: 'K', factor: 1 });

  test('says that it is invented, and around which law', () => {
    expect(diffusivities.length).toBeGreaterThan(1);
    expect(sample(diffusivities)!.split('\n')[0]).toBe(
      `# Sample data: invented values scattered at random around the mean law of the ${diffusivities.length} records shown, for a demonstration`
    );
    const e = diffusivities[0]!;
    expect(sample([e])!.split('\n')[0]).toBe(`# Sample data: invented values scattered at random around the law of ${e.label} (${e.material}), for a demonstration`);
  });
  // the middle 60% of the range of the records, in 1/T
  const span = 1 / law.range[0] - 1 / law.range[1];
  const middle = [1 / (1 / law.range[0] - 0.2 * span), 1 / (1 / law.range[1] + 0.2 * span)];
  test('six to eight points in the middle of the range of the records, near the mean law', () => {
    for (let k = 0; k < 50; k++) {
      const p = read(sample(diffusivities)!);
      expect(p.T.length).toBeGreaterThanOrEqual(6);
      expect(p.T.length).toBeLessThanOrEqual(8);
      p.T.forEach((T, i) => {
        expect(T).toBeGreaterThanOrEqual(Math.floor(middle[0]!));
        expect(T).toBeLessThanOrEqual(Math.ceil(middle[1]!));
        // a factor of 1.35 is one standard deviation: 5 of them never happen
        expect(Math.abs(Math.log(p.y[i]! / valueAt(law, T)))).toBeLessThan(1.5 + 0.01);
      });
    }
  });
  test('new values each time', () => {
    expect(sample(diffusivities)).not.toBe(sample(diffusivities));
  });
  test('the same values from the same generator', () => {
    let seed = 1;
    const random = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
    const first = sample(diffusivities, random);
    seed = 1;
    expect(sample(diffusivities, random)).toBe(first);
  });
  test('none without a record that has a range', () => {
    expect(sample([])).toBeNull();
  });
});

test('the fit of a dataset is drawn and answers the pointer, when asked', () => {
  const T = [500, 700, 900];
  const own: Dataset[] = [{ id: 'a', name: 'a', property: 'diffusivity', law: null, T, y: T.map((t) => Math.exp(-0.5 / (K_B * t))) }];
  const options = { inverse: false, showPoints: true, focus: null, mean: null, spread: [], unit: 'm²/s', own };
  expect(layers([], new Map(), options).own[0]!.fit).toBeNull();
  const l = layers([], new Map(), { ...options, ownFit: true });
  expect(l.own[0]!.fit!.x[0]).toBe(500);
  expect(l.own[0]!.fit!.x.at(-1)).toBe(900);
  const tip = l.targets.find((t) => t.hover.title === 'Arrhenius fit of a')!;
  expect(tip.hover.lines[0]).toBe('1.00 m²/s, 0.500 eV, from 3 points');
});

test('a law typed is drawn as a line, and the axes take it in', () => {
  const given = { preExp: 1e-2, energy: 2, range: [300, 400] as [number, number] };
  const own: Dataset[] = [{ id: 'law', name: 'Your law', property: 'diffusivity', law: null, T: [], y: [], given }];
  const options = { inverse: false, showPoints: true, focus: null, mean: null, spread: [], unit: 'm²/s', own };
  const l = layers([], new Map(), options);
  expect(l.own[0]!.given).toBe(true);
  expect(l.own[0]!.fit!.y[0]).toBeCloseTo(valueAt(given, 300), 40);
  const domain = extent(l)!;
  expect(domain.x[0]).toBeLessThan(300);
  expect(domain.x[1]).toBeGreaterThan(400);
  expect(domain.y[0]).toBeLessThan(valueAt(given, 300));
});
