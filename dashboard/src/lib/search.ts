// The search over the whole database: every word typed has to be in the
// record, at the start of a word of its texts, whatever the case and accents.
import { label, type Entry } from './data/entries.ts';
import type { Isotope, Material, Property, SiteData } from './data/types.ts';

/** A text of a record that can be searched */
interface Field {
  /** what the text is, shown before the passage found; null for the words
   * that find a record without being written in it */
  name: string | null;
  text: string;
  folded: string;
  /** how much a word found here counts */
  weight: number;
}

export interface Searchable {
  entry: Entry;
  property: string;
  fields: Field[];
}

/** A piece of text, and whether it is what was searched */
export type Piece = [text: string, found: boolean];

export interface Result {
  entry: Entry;
  property: string;
  /** "Frauenfelder 1969" */
  label: Piece[];
  title: Piece[];
  /** another result has the same label, property, material and isotope */
  twin: boolean;
  /** where the words that are neither in the title nor above it were found */
  passages: { name: string; pieces: Piece[] }[];
}

// Words people use for what a record holds under another name
const PROPERTY_WORDS: { [p in Property]: string } = {
  diffusivity: 'diffusion coefficient',
  solubility: 'solubility constant coefficient Sieverts Henry',
  permeability: 'permeation coefficient',
  recombination_coeff: 'recombination coefficient surface Kr',
  dissociation_coeff: 'dissociation coefficient surface Kd'
};
const ISOTOPE_WORDS: { [i in Isotope]: string } = { H: 'protium', D: 'deuterium', T: 'tritium' };
const IGNORED = new Set(['a', 'an', 'and', 'at', 'by', 'for', 'from', 'in', 'of', 'on', 'or', 'the', 'to', 'with']);

/** Lower case without accents, each character at the place it had */
export function fold(text: string): string {
  return text.replace(/[A-Z]+|[^\x00-\x7f]/gu, (c) => {
    if ('–—−‐‑'.includes(c)) return '-';
    if (c === '’') return "'";
    const plain = ({ ø: 'o', Ø: 'o', ł: 'l', Ł: 'l', ı: 'i' } as Record<string, string>)[c];
    const folded = plain ?? c.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase();
    return folded.length === c.length ? folded : c;
  });
}

/** The words of a question, folded. A DOI may be given as a link. */
export function words(question: string): string[] {
  return [
    ...new Set(
      question
        .normalize('NFC')
        .replace(/https?:\/\/(dx\.)?doi\.org\//gi, '')
        .split(/\s+/)
        // "in" links two words, "In" may be indium
        .filter((word) => !IGNORED.has(word))
        .map((word) => fold(word).replace(/^["'(,;.]+|["'),;.:]+$/g, ''))
        .filter(Boolean)
    )
  ];
}

const kind = (c: string | undefined) => (!c ? '' : /\p{N}/u.test(c) ? 'digit' : /\p{L}/u.test(c) ? 'letter' : '');
/** Whether a word starts or ends between two characters: also in SS|316|L and Li|Pb */
function boundary(before: string | undefined, after: string | undefined): boolean {
  const [a, b] = [kind(before), kind(after)];
  return !a || !b || a !== b || (/\p{Ll}/u.test(before!) && /\p{Lu}/u.test(after!));
}

/** Where a word is in a field. One or two letters (W, Be) have to be the whole word. */
function places(word: string, { text, folded }: { text: string; folded: string }): number[] {
  const found: number[] = [];
  for (let i = folded.indexOf(word); i >= 0; i = folded.indexOf(word, i + 1)) {
    const end = i + word.length;
    if (boundary(text[i - 1], text[i]) && (word.length > 2 || boundary(text[end - 1], text[end]))) found.push(i);
  }
  return found;
}

/** What a word found in a field counts: more when it is the whole text, or one
 * of the names of a list (Be rather than FLiBe) */
const worth = (word: string, field: Field) => field.weight + (field.folded.split(', ').includes(word) ? 5 : 0);

/** The text cut in pieces around the words */
function mark(text: string, question: string[]): Piece[] {
  const field = { text, folded: fold(text) };
  const hit = new Array<boolean>(text.length).fill(false);
  for (const word of question) for (const i of places(word, field)) hit.fill(true, i, i + word.length);
  const pieces: Piece[] = [];
  for (let i = 0; i < text.length; i++) {
    const last = pieces.at(-1);
    if (last && last[1] === hit[i]) last[0] += text[i];
    else pieces.push([text[i]!, hit[i]!]);
  }
  return pieces;
}

const AROUND = 60;
/** The part of a long text around the first of some words, cut between words */
function excerpt(field: Field, around: string[], question: string[]): Piece[] {
  const { text } = field;
  const first = Math.min(...around.flatMap((word) => places(word, field)));
  let start = Math.max(0, first - AROUND);
  let end = Math.min(text.length, first + 2 * AROUND);
  if (start > 0) start = Math.min(first, text.indexOf(' ', start) + 1 || first);
  if (end < text.length) end = Math.max(text.lastIndexOf(' ', end), first + AROUND);
  const pieces = mark(text.slice(start, end), question);
  if (start > 0) pieces.unshift(['… ', false]);
  if (end < text.length) pieces.push([' …', false]);
  return pieces;
}

/** Prepares the texts of every record. Only what a record shows is searched,
 * so that the reader can find the passage once the record is open. */
export function searchable(entries: Entry[], materials: Material[], site: SiteData): Searchable[] {
  const registry = new Map(materials.map((m) => [m.id, m]));
  const labels = new Map(site.properties.map((p) => [p.id, p.label]));
  return entries.map((entry) => {
    const { record: r, source } = entry;
    const fields: Field[] = [];
    const add = (name: string | null, weight: number, ...texts: (string | null | undefined)[]) => {
      for (const raw of texts) {
        if (!raw) continue;
        const text = raw.normalize('NFC');
        fields.push({ name, weight, text, folded: fold(text) });
      }
    };
    const property = labels.get(r.property) ?? r.property;
    const material = registry.get(r.material);
    const names = [material?.code ?? '', ...(material?.aliases ?? []), r.material.replaceAll('_', ' ')].filter(
      (name, k, list) => name && list.findIndex((other) => fold(other) === fold(name)) === k
    );
    const people = (source.authors?.length ? source.authors : (source.editors ?? [])).map((p) => p.family);
    // '' is the heading of a result: not repeated as a passage
    add('', 5, label(source), people[0]);
    add('', 5, property, entry.material, r.isotope);
    add('title', 3, source.title);
    add('Identifier', 4, entry.id);
    add('Material', 4, names.join(', '));
    add(null, 2, 'hydrogen', PROPERTY_WORDS[r.property], ISOTOPE_WORDS[r.isotope], site.materials[r.material]?.group);
    add('Material family', 2, material?.families?.join(', '));
    add('Authors', 4, people.join(', '));
    add('Journal', 2, source.journal);
    add('DOI', 4, r.source.doi ?? source.doi);
    add('Location in the paper', 1, r.source.location);
    if (r.method !== 'unknown') add('Method', 2, r.method?.replaceAll('-', ' '));
    add('Sample', 2, r.sample?.form, r.sample?.surface, r.sample?.purity);
    add('Note', 1, r.note);
    add('Open question', 1, ...(r.curation.flags ?? []));
    add('Correction', 1, ...(r.curation.errata ?? []));
    for (const check of r.curation.verifications ?? []) add('Check against the paper', 1, check.note);
    const steps = [...(r.transformations ?? []), ...(r.htm_assumptions ?? [])].map((s) => s.rationale);
    add('What HTM did', 1, ...new Set(steps));
    if (r.reported.form === 'derived') add('What HTM did', 1, r.reported.rationale);
    if (r.reported.form === 'points') {
      add('Data points', 1, r.reported.digitised_from);
      if (r.normalized.selected === 'author_fit') add('Choice of the fit', 1, r.reported.selection_note);
    }
    return { entry, property, fields };
  });
}

/** The records that hold every word, those that match best first */
export function search(all: Searchable[], question: string): Result[] {
  const asked = words(question);
  if (!asked.length) return [];
  const found: { item: Searchable; score: number; best: (Field | undefined)[] }[] = [];
  for (const item of all) {
    const best = asked.map((word) => {
      let field: Field | undefined;
      for (const f of item.fields) {
        if ((!field || worth(word, f) > worth(word, field)) && places(word, f).length) field = f;
      }
      return field;
    });
    if (best.every(Boolean)) {
      found.push({ item, best, score: asked.reduce((sum, word, k) => sum + worth(word, best[k]!), 0) });
    }
  }
  const heading = ({ entry: e, property }: Searchable) => [e.label, property, e.material, e.record.isotope].join();
  const headings = new Map<string, number>();
  for (const { item } of found) headings.set(heading(item), (headings.get(heading(item)) ?? 0) + 1);
  return found
    .sort(
      (a, b) =>
        b.score - a.score ||
        a.item.entry.label.localeCompare(b.item.entry.label) ||
        a.item.entry.id.localeCompare(b.item.entry.id)
    )
    .map(({ item, best }) => {
      const { entry, property, fields } = item;
      // the words the first two lines of the result already show need no passage
      const above = fields.filter((f) => f.name === '' || f.name === 'title');
      const rest = asked.filter((word) => !above.some((f) => places(word, f).length));
      const from = new Set(best.filter((f, k) => f?.name && rest.includes(asked[k]!)) as Field[]);
      return {
        entry,
        property,
        label: mark(entry.label, asked),
        title: mark(entry.source.title, asked),
        twin: headings.get(heading(item))! > 1,
        passages: [...from].slice(0, 2).map((f) => ({ name: f.name!, pieces: excerpt(f, rest, asked) }))
      };
    });
}
