import { readFileSync } from 'node:fs';
import { expect, test } from 'vitest';
import { entries } from '#lib/data/entries.ts';
import type { Database, SiteData } from '#lib/data/types.ts';
import { fold, search, searchable, words, type Piece } from '#lib/search.ts';

const site = process.env.HTM_SITE ?? '../_site';
const read = <T>(path: string): T => JSON.parse(readFileSync(`${site}/${path}`, 'utf-8'));
const data = read<SiteData>('data/dashboard.json');
const db = read<Database>('htm-data.json');
const all = searchable(entries(db, data), db.materials, data);

const ids = (question: string) => search(all, question).map((r) => r.entry.id);
const materials = (question: string) => new Set(search(all, question).map((r) => r.entry.record.material));
const found = (pieces: Piece[]) => pieces.filter(([, hit]) => hit).map(([text]) => text);

test('every record is found by its identifier, first', () => {
  for (const r of db.records) expect(ids(r.id)[0], r.id).toBe(r.id);
});

test('a DOI is found, also as a link', () => {
  const expected = db.records.filter((r) => r.source.doi === '10.1116/1.1492699').map((r) => r.id);
  expect(expected).toContain('htm:W-D-H-frauenfelder1969');
  for (const doi of ['10.1116/1.1492699', 'https://doi.org/10.1116/1.1492699']) {
    expect(ids(doi)).toEqual(expect.arrayContaining(expected));
  }
});

test('case and accents do not matter, and the text keeps its places', () => {
  expect(fold('Völkl–Ångström ŁØ')).toBe('volkl-angstrom lo');
  for (const text of db.sources.map((s) => s.title)) expect(fold(text)).toHaveLength(text.length);
  expect(ids('bercot')).toEqual(ids('BERÇOT'));
  expect(ids('bercot').length).toBeGreaterThan(0);
});

test('every word has to be found, in any order', () => {
  const both = ids('frauenfelder solubility');
  expect(both).toContain('htm:W-S-H-frauenfelder1969');
  expect(both).not.toContain('htm:W-D-H-frauenfelder1969');
  expect(ids('solubility frauenfelder')).toEqual(both);
  expect(ids('frauenfelder zzzz')).toEqual([]);
});

test('a symbol is a whole word, and its material comes first', () => {
  for (const [symbol, material] of [['W', 'tungsten'], ['Be', 'beryllium'], ['V', 'vanadium'], ['C', 'graphite']]) {
    const n = db.records.filter((r) => r.material === material).length;
    const first = search(all, symbol!).slice(0, n);
    expect(new Set(first.map((r) => r.entry.record.material)), symbol).toEqual(new Set([material]));
  }
});

test('materials are found by their other names and their family', () => {
  for (const name of ['Pb-17Li', 'PbLi', 'Li17Pb83']) expect(materials(name), name).toContain('lipb');
  expect(materials('316L')).toContain('316l_steel');
  expect(materials('molten salt')).toEqual(expect.objectContaining(new Set(['flibe', 'flinak'])));
});

test('usual words for a property or an isotope find it', () => {
  expect(ids('diffusion coefficient of hydrogen in tungsten')).toContain('htm:W-D-H-frauenfelder1969');
  const tritium = search(all, 'tritium diffusivity');
  expect(tritium.length).toBeGreaterThan(5);
  const shown = db.records.filter((r) => r.isotope === 'T' && r.property === 'diffusivity').map((r) => r.id);
  expect(tritium.map((r) => r.entry.id)).toEqual(expect.arrayContaining(shown));
});

test('a word starts where the text has a new word', () => {
  // "tin" is not found in "sputtering"
  for (const r of search(all, 'tin')) {
    const pieces = [r.label, r.title, ...r.passages.map((p) => p.pieces)].flatMap(found);
    for (const piece of pieces) expect(piece.toLowerCase()).toMatch(/^tin/);
  }
  expect(words('"tungsten," (1969)')).toEqual(['tungsten', '1969']);
  expect(words('In')).toEqual(['in']);
  expect(words('of the')).toEqual([]);
});

test('a word of a note comes with its passage, marked', () => {
  const noted = all.find(({ entry }) => (entry.record.note?.length ?? 0) > 400)!;
  // a word near the end of the note, that nothing else of the record holds
  const note = noted.entry.record.note!;
  const elsewhere = noted.fields.filter((f) => f.name !== 'Note').map((f) => f.folded).join(' ');
  const word = note.slice(300).match(/\p{L}{6,}/gu)!.find((w) => !elsewhere.includes(fold(w)) && !fold(note.slice(0, 300)).includes(fold(w)))!;
  const result = search(all, `${noted.entry.id} ${word}`)[0]!;
  expect(result.entry.id).toBe(noted.entry.id);
  const passage = result.passages.find((p) => p.name === 'Note')!;
  expect(found(passage.pieces).map(fold)).toContain(fold(word));
  expect(passage.pieces.map(([text]) => text).join('').length).toBeLessThan(260);
});

test('nothing asked, nothing found', () => {
  expect(search(all, '  ')).toEqual([]);
  expect(search(all, 'of')).toEqual([]);
});

test('the first author comes before the others, and look-alikes are told apart', () => {
  const results = search(all, 'volkl');
  const first = results.findIndex((r) => !fold(r.entry.label).startsWith('volkl'));
  expect(first).toBeGreaterThan(0);
  expect(results.slice(first).some((r) => fold(r.entry.label).startsWith('volkl'))).toBe(false);
  const twins = search(all, 'tungsten').filter((r) => r.twin);
  expect(twins.length).toBeGreaterThan(1);
});
