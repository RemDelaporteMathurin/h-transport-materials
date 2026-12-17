// Reads the site pages/build.py wrote, so that a change of the record format
// shows here.
import { readFileSync } from 'node:fs';
import { expect, test } from 'vitest';
import { bandFactors } from '#lib/arrhenius.ts';
import { entries } from '#lib/data/entries.ts';
import type { Database, SiteData } from '#lib/data/types.ts';

const site = process.env.HTM_SITE ?? '../_site';
const read = <T>(path: string): T => JSON.parse(readFileSync(`${site}/${path}`, 'utf-8'));
const data = read<SiteData>('data/dashboard.json');

test.each(['htm-data.json', 'data/dev/htm-data.json'])('every record of %s can be shown', (path) => {
  const db = read<Database>(path);
  const all = entries(db, data);
  expect(all.length).toBe(db.records.length);
  for (const e of all) {
    expect(e.preExp, e.id).toBeGreaterThan(0);
    expect(Number.isFinite(e.energy), e.id).toBe(true);
    expect(e.unit, e.id).not.toBe('');
    if (e.range) expect(e.range[0], e.id).toBeLessThanOrEqual(e.range[1]);
    if (e.points) {
      expect(e.points.T.length, e.id).toBe(e.points.y.length);
      expect([...e.points.T, ...e.points.y].every(Number.isFinite), e.id).toBe(true);
      const { y, errors } = e.points;
      if (errors) {
        expect([errors.low.length, errors.high.length], e.id).toEqual([y.length, y.length]);
        y.forEach((v, k) => {
          expect(errors.low[k] ?? v, e.id).toBeLessThanOrEqual(v * (1 + 1e-6));
          expect(errors.high[k] ?? v, e.id).toBeGreaterThanOrEqual(v * (1 - 1e-6));
        });
      }
    }
    if (e.band) {
      const [low, high] = bandFactors(e.band, e.range?.[0] ?? 600);
      expect(low, e.id).toBeLessThanOrEqual(1);
      expect(high, e.id).toBeGreaterThanOrEqual(1);
      expect(Number.isFinite(high), e.id).toBe(true);
    }
    expect(['constant', 'reported', 'derived', 'htm_refit', 'author_fit']).toContain(e.record.normalized.selected);
    expect(data.material_groups, e.id).toContain(data.materials[e.record.material]?.group);
  }
});
