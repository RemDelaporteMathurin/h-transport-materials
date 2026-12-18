import { spawnSync } from 'node:child_process';
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { afterAll, describe, expect, test } from 'vitest';
import { entries as toEntries, type Entry } from '#lib/data/entries.ts';
import type { Database, SiteData } from '#lib/data/types.ts';
import { fileName, selectionCsv, selectionJson } from '#lib/export.ts';

const site = process.env.HTM_SITE ?? '../_site';
const read = <T>(path: string): T => JSON.parse(readFileSync(`${site}/${path}`, 'utf-8'));
const data = read<SiteData>('data/dashboard.json');
const db = read<Database>('htm-data.json');
const all = toEntries(db, data);
const selection = { view: 'https://example.org/?property=diffusivity&material=tungsten', version: db.data_version };
const tungsten = all.filter((e) => e.record.property === 'diffusivity' && e.record.material === 'tungsten');
const page = (e: Entry) => `https://example.org/records/${e.file}/`;

/** Parses a CSV written by selectionCsv: comment lines, then quoted cells */
function parseCsv(text: string): string[][] {
  const rows: string[][] = [];
  let row: string[] = [];
  let cell = '';
  let quoted = false;
  const lines = text.split('\r\n').filter((l) => !l.startsWith('#')).join('\r\n');
  for (let i = 0; i < lines.length; i++) {
    const c = lines[i]!;
    if (quoted) {
      if (c === '"' && lines[i + 1] === '"') (cell += '"'), i++;
      else if (c === '"') quoted = false;
      else cell += c;
    } else if (c === '"') quoted = true;
    else if (c === ',') row.push(cell), (cell = '');
    else if (c === '\r' && lines[i + 1] === '\n') row.push(cell), rows.push(row), (row = []), (cell = ''), i++;
    else cell += c;
  }
  row.push(cell);
  rows.push(row);
  return rows;
}

describe('JSON', () => {
  const out = JSON.parse(selectionJson(db, tungsten, selection));
  test('holds the records shown, as the database holds them', () => {
    expect(out.records.map((r: { id: string }) => r.id).sort()).toEqual(tungsten.map((e) => e.id).sort());
    expect(out.records[0]).toEqual(db.records.find((r) => r.id === out.records[0].id));
    expect(out.schema_version).toBe(db.schema_version);
    expect(out.data_version).toBe(db.data_version);
    expect(out.selection).toEqual({ ...selection, records: tungsten.length });
  });
  test('with their sources and materials, and no others', () => {
    expect(out.materials.map((m: { id: string }) => m.id)).toEqual(['tungsten']);
    expect(new Set(out.sources.map((s: { key: string }) => s.key))).toEqual(new Set(tungsten.map((e) => e.source.key)));
  });
});

describe('CSV', () => {
  const text = selectionCsv(tungsten, selection, page);
  const [header, ...rows] = parseCsv(text);
  test('says where the records come from', () => {
    expect(text).toMatch(new RegExp(`^# H-Transport Materials, database ${db.data_version}: ${tungsten.length} records\\r\\n`));
    expect(text).toContain(`# view: ${selection.view}`);
  });
  test('one row per record, the values as the database holds them', () => {
    expect(header).toContain('pre_exponential (meter ** 2 / second)');
    expect(rows).toHaveLength(tungsten.length);
    const at = (name: string) => header!.indexOf(name);
    for (const [i, e] of tungsten.entries()) {
      const row = rows[i]!;
      expect(row[at('id')]).toBe(e.id);
      expect(Number(row[at('pre_exponential (meter ** 2 / second)')])).toBe(e.preExp);
      expect(Number(row[at('activation_energy (eV)')])).toBe(e.energy);
      expect(row[at('record_page')]).toBe(page(e));
    }
  });
  test('cells with commas or quotes are quoted', () => {
    const odd = { ...tungsten[0]!, label: 'Smith, "Jr" 2000' };
    const [, row] = parseCsv(selectionCsv([odd], selection, page));
    expect(row).toContain('Smith, "Jr" 2000');
  });
});

test('the file is named after the view', () => {
  expect(fileName('diffusivity', ['tungsten'], '2026.2', 'json')).toBe('htm-diffusivity-tungsten-2026.2.json');
  expect(fileName('solubility', ['a', 'b', 'c', 'd'], 'main', 'csv')).toBe('htm-solubility-main.csv');
  expect(fileName('diffusivity', ['316l_steel'], '2026.2', 'csv')).toBe('htm-diffusivity-316l_steel-2026.2.csv');
});

/** Python with the HTM package; CI always has it */
const python = (() => {
  const run = (code: string, args: string[] = []) => spawnSync('python', ['-c', code, ...args], { encoding: 'utf-8' });
  const ok = run('import h_transport_materials').status === 0;
  if (!ok && process.env.CI) throw new Error('CI needs Python with h_transport_materials');
  return ok ? run : null;
})();

describe.skipIf(!python)('the package reads the JSON export', () => {
  const dir = mkdtempSync(join(tmpdir(), 'htm-export-'));
  afterAll(() => rmSync(dir, { recursive: true, force: true }));
  // a computed record, exported without the records it comes from
  const derived = all.filter((e) => e.record.reported.form === 'derived').slice(0, 1);
  test.each([
    ['tungsten', tungsten],
    ['a computed record alone', derived]
  ])('%s', (_, shown) => {
    expect(shown.length).toBeGreaterThan(0);
    const file = join(dir, 'export.json');
    writeFileSync(file, selectionJson(db, shown, selection));
    const out = python!(
      'import sys, h_transport_materials as htm\nprint("\\n".join(sorted(p.record_id for p in htm.load(sys.argv[1]))))',
      [file]
    );
    expect(out.status, out.stderr).toBe(0);
    expect(out.stdout.trim().split(/\r?\n/)).toEqual(shown.map((e) => e.id).sort());
  });
});
