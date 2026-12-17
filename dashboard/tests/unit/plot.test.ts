import { readFileSync } from 'node:fs';
import { describe, expect, test } from 'vitest';
import { mean } from '#lib/arrhenius.ts';
import { entries as toEntries } from '#lib/data/entries.ts';
import type { Database, SiteData } from '#lib/data/types.ts';
import { extent, layers, logTicks, nearest, power } from '#lib/plot.ts';

const site = process.env.HTM_SITE ?? '../_site';
const read = <T>(path: string): T => JSON.parse(readFileSync(`${site}/${path}`, 'utf-8'));
const data = read<SiteData>('data/dashboard.json');
const all = toEntries(read<Database>('htm-data.json'), data);
const tungsten = all.filter((e) => e.record.material === 'tungsten' && e.record.property === 'diffusivity');
const options = { inverse: true, showPoints: true, focus: null, mean: null, spread: [], unit: 'm²/s' };

describe('what is drawn', () => {
  const drawn = layers(tungsten, new Map(), options);

  test('one curve per record, and the points of those that have some', () => {
    expect(drawn.curves.map((c) => c.id)).toEqual(tungsten.map((e) => e.id));
    expect(drawn.points.map((p) => p.id)).toEqual(tungsten.filter((e) => e.points).map((e) => e.id));
    expect(layers(tungsten, new Map(), { ...options, showPoints: false }).points).toEqual([]);
  });

  test('1000/T or T on the horizontal axis', () => {
    const inT = layers(tungsten, new Map(), { ...options, inverse: false });
    const [a, b] = [drawn.curves[0]!, inT.curves[0]!];
    expect(a.x[0]).toBeCloseTo(1000 / b.x[0]!);
  });

  test('every point answers the pointer and leads to its record', () => {
    const ids = new Set(drawn.targets.map((t) => t.id));
    for (const e of tungsten) expect(ids).toContain(e.id);
    expect(drawn.targets[0]!.hover.lines[1]).toMatch(/^\d+ K: .+ m²\/s$/);
  });

  test('the mean is drawn after the records, and the band only for the record in focus', () => {
    const withMean = layers(tungsten, new Map(), { ...options, mean: mean(tungsten) });
    expect(withMean.mean?.x.length).toBeGreaterThan(1);
    // a band as a paper prints one: the released databases may hold none yet
    const plain = tungsten.find((e) => e.range && e.range[0] !== e.range[1])!;
    const banded = { ...plain, id: 'htm:banded', band: { from: 'paper' as const, low: 0.5, high: 2, meaning: 'std' } };
    expect(layers([banded, ...tungsten], new Map(), options).band).toBeNull();
    expect(layers([banded, ...tungsten], new Map(), { ...options, focus: banded.id }).band?.id).toBe(banded.id);
    expect(layers([banded], new Map(), options).band?.id).toBe(banded.id);
  });
});

test('the axes cover everything drawn, with a margin', () => {
  const drawn = layers(tungsten, new Map(), options);
  const d = extent(drawn)!;
  for (const c of drawn.curves) {
    for (const [k, x] of c.x.entries()) {
      expect(x).toBeGreaterThan(d.x[0]);
      expect(x).toBeLessThan(d.x[1]);
      expect(c.y[k]).toBeGreaterThan(d.y[0]);
      expect(c.y[k]).toBeLessThan(d.y[1]);
    }
  }
  expect(extent(layers([], new Map(), options))).toBeNull();
});

test('a single value still gets axes of some width', () => {
  const single = all.find((e) => e.range && e.range[0] === e.range[1]);
  if (!single) return;
  const d = extent(layers([single], new Map(), options))!;
  expect(d.x[1]).toBeGreaterThan(d.x[0]);
  expect(d.y[1]).toBeGreaterThan(d.y[0]);
});

describe('ticks of the logarithmic axis', () => {
  test('powers of ten over several decades', () => {
    expect(logTicks([1e-12, 1e-6]).map((t) => t.label)).toEqual(['10⁻¹²', '10⁻¹¹', '10⁻¹⁰', '10⁻⁹', '10⁻⁸', '10⁻⁷', '10⁻⁶']);
  });
  test('fewer of them over many decades', () => {
    expect(logTicks([1e-30, 1e10]).length).toBeLessThanOrEqual(9);
  });
  test('2 and 5 times them over two decades', () => {
    expect(logTicks([1e21, 4e22]).map((t) => t.label)).toEqual(['10²¹', '2×10²¹', '5×10²¹', '10²²', '2×10²²']);
  });
  test('2 and 5 times them over one decade', () => {
    expect(logTicks([1e-8, 9e-8]).map((t) => t.label)).toEqual(['10⁻⁸', '2×10⁻⁸', '5×10⁻⁸']);
  });
  test('powers', () => {
    expect([power(0), power(3), power(-11)]).toEqual(['10⁰', '10³', '10⁻¹¹']);
  });
});

test('the nearest target within reach', () => {
  const targets = [
    { px: 0, py: 0, name: 'a' },
    { px: 10, py: 10, name: 'b' }
  ];
  expect(nearest(targets, 8, 9)?.name).toBe('b');
  expect(nearest(targets, 100, 100)).toBeNull();
});
