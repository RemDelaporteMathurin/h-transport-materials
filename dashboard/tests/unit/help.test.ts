import { existsSync, readFileSync } from 'node:fs';
import { expect, test } from 'vitest';
import { readHelp } from '#lib/help.ts';

const text = readFileSync('src/lib/help.md', 'utf-8');
const questions = readHelp(text).flatMap((g) => g.questions);

test('every question has an address of its own and an answer', () => {
  expect(questions.length).toBeGreaterThan(10);
  expect(new Set(questions.map((q) => q.id)).size).toBe(questions.length);
  for (const q of questions) expect(q.answer, q.id).toMatch(/^<p>|^<ul>/);
  expect(text).not.toContain('—');
});

test('a question without an address stops the build', () => {
  expect(() => readHelp('# Group\n\n## Why?\n\nBecause.')).toThrow('Why?');
});

test('the documentation pages it links to exist, with the sections', () => {
  const links = [...text.matchAll(/\(site:docs\/(.+?)\.html(?:#(.+?))?\)/g)];
  expect(links.length).toBeGreaterThan(3);
  for (const [, page, section] of links) {
    const source = `../docs/${page}.rst`;
    expect(existsSync(source), source).toBe(true);
    const titles = readFileSync(source, 'utf-8').match(/^.+(?=\r?\n[-=^]{3,}\r?$)/gm) ?? [];
    const ids = titles.map((t) => t.toLowerCase().replace(/[^a-z0-9]+/g, '-'));
    if (section) expect(ids, source).toContain(section);
  }
});
