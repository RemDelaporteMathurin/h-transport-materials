// The contribution wizard: it helps fill the new-record issue form of the
// repository, then opens it filled in. The bot reads the issue as it reads any
// other: the wizard writes no record itself. What it checks mirrors the bot
// (h_transport_materials/records/contribute.py), which has the last word.
import type { Law as LawValues } from './arrhenius.ts';
import type { ContributeData, Isotope, Law, Property, PropertyInfo, SiteData, UnitFactor } from './data/types.ts';
import { readTable } from './overlay.ts';

/** Field id of the issue form -> what was typed or chosen, as the form writes it */
export type Draft = { [field: string]: string };

export const STEPS = ['The paper', 'What it measures', 'The values', 'Sample and notes', 'Check and send'] as const;

export const OTHER_MATERIAL = 'other (describe it in the notes)';
const LAW_NA = 'Not applicable (diffusivity and surface coefficients)';

// ---- reading what is typed, as the bot reads it ----

/** A DOI from what is pasted: a bare DOI, doi:..., or an address of doi.org */
export function cleanDoi(text: string): string {
  return text
    .trim()
    .replace(/^(?:https?:\/\/)?(?:dx\.)?doi\.org\//i, '')
    .replace(/^doi:\s*/i, '')
    .trim();
}
export const isDoi = (doi: string) => /^10\.\d{4,9}\/\S+$/.test(doi);

const SUPERSCRIPTS: { [c: string]: string } = { '⁰': '0', '¹': '1', '²': '2', '³': '3', '⁴': '4', '⁵': '5', '⁶': '6', '⁷': '7', '⁸': '8', '⁹': '9', '⁻': '-', '⁺': '+' };

/** '4.1e-3', '4.1 × 10^-3', '4.1x10⁻³' or '4,1e-3' -> number, or null (contribute.parse_number) */
export function parseNumber(text: string): number | null {
  const plain = text
    .trim()
    .replace(/[−–‒]/g, '-')
    .replace(/[⁰¹²³⁴⁵⁶⁷⁸⁹⁻⁺]+/g, (run) => '^' + [...run].map((c) => SUPERSCRIPTS[c]).join(''))
    .replace(/\s+/g, '');
  const m = plain.match(/^([-+]?\d*[.,]?\d+)(?:[x×·*]10\^?([-+]?\d+)|[eE]([-+]?\d+))?$/);
  if (!m) return null;
  const mantissa = Number(m[1]!.replace(',', '.'));
  const exponent = m[2] ?? m[3];
  return exponent ? Number(`${mantissa}e${exponent}`) : mantissa;
}

/** A unit as the wizard offers it, compared without spaces or case */
const sameUnit = (a: string, b: string) => a.replace(/\s+/g, '').toLowerCase() === b.replace(/\s+/g, '').toLowerCase();
export function unitFactor(units: UnitFactor[], typed: string): number | null {
  return units.find((u) => sameUnit(u.label, typed))?.factor ?? null;
}

// ---- the paper, from Crossref ----

export interface Paper {
  title: string;
  authors: string[];
  year: number | null;
  journal: string | null;
}

/** The title, authors, year and journal of a DOI, asked of Crossref from the
 * reader's browser (decided on 18 December 2026). null when Crossref does not know it. */
export async function crossref(doi: string, signal?: AbortSignal): Promise<Paper | null> {
  const response = await fetch(`https://api.crossref.org/works/${encodeURIComponent(doi)}`, { signal });
  if (response.status === 404) return null;
  if (!response.ok) throw new Error(`Crossref answered ${response.status}`);
  return paper(((await response.json()) as { message: CrossrefWork }).message);
}

interface CrossrefWork {
  title?: string[];
  author?: { given?: string; family?: string; name?: string }[];
  issued?: { 'date-parts'?: (number | null)[][] };
  'container-title'?: string[];
}
export function paper(work: CrossrefWork): Paper {
  return {
    title: work.title?.[0]?.trim() || '[no title at Crossref]',
    authors: (work.author ?? []).map((a) => a.name ?? [a.given, a.family].filter(Boolean).join(' ')).filter(Boolean),
    year: work.issued?.['date-parts']?.[0]?.[0] ?? null,
    journal: work['container-title']?.[0] ?? null
  };
}

// ---- what the choices mean ----

export const propertyOf = (draft: Draft, properties: PropertyInfo[]): PropertyInfo | undefined =>
  properties.find((p) => p.form_label === draft.property);
export function lawOf(draft: Draft, property: PropertyInfo | undefined): Law | undefined {
  if (!property) return undefined;
  if (property.laws.length === 1) return property.laws[0]!.id;
  return property.laws.find((l) => l.form_label === draft.law)?.id;
}
/** Units the wizard converts for the preview of a property and law */
export function unitsOf(data: ContributeData, property: Property | undefined, law: Law | undefined): UnitFactor[] {
  return data.units.find((u) => u.property === property && u.law === (law ?? null))?.units ?? [];
}

export const FORM = {
  law: 'An Arrhenius law (pre-exponential factor and activation energy)',
  points: 'Data points',
  both: "Data points and the authors' Arrhenius fit of them"
};
export const givesLaw = (draft: Draft) => draft.form === FORM.law || draft.form === FORM.both;
export const givesPoints = (draft: Draft) => draft.form === FORM.points || draft.form === FORM.both;
const LET_HTM_DECIDE = /^Let HTM decide/;

/** Rows of points as the preview reads them: NaN where a point has no error bar (-) */
export function pointRows(text: string): { rows: number[][]; skipped: number } {
  const t = readTable(text, true);
  return { rows: t.rows, skipped: t.skipped.length };
}

/** The temperature range typed, each end null when empty or unreadable */
function typedRange(draft: Draft): [number | null, number | null] {
  const end = (id: string) => (draft[id]?.trim() ? parseNumber(draft[id]!) : null);
  return [end('t_min'), end('t_max')];
}

// ---- what each step needs ----

/** What is missing or wrong in a step: empty when it can go on */
export function problems(step: number, draft: Draft, data: ContributeData, properties: PropertyInfo[]): string[] {
  const out: string[] = [];
  const v = (id: string) => (draft[id] ?? '').trim();
  if (step === 0) {
    if (!v('doi')) out.push('Give the DOI of the paper.');
    else if (!isDoi(cleanDoi(v('doi')))) out.push('The DOI should look like 10.1016/j.jnucmat.2020.152000.');
  }
  if (step === 1) {
    const property = propertyOf(draft, properties);
    if (!property) out.push('Choose the property.');
    else if (property.laws.length > 1 && lawOf(draft, property) === undefined) out.push(`Choose the law of the ${property.label.toLowerCase()}.`);
    if (!v('material')) out.push('Choose the material.');
    if (!v('isotope')) out.push('Choose the isotope.');
  }
  if (step === 2) {
    if (!v('form')) out.push('Say what the paper gives.');
    if (givesLaw(draft)) {
      if (parseNumber(v('pre_exp')) === null) out.push('Give the pre-exponential factor as a number, like 4.1e-3.');
      if (!v('pre_exp_unit')) out.push('Give the unit of the pre-exponential factor.');
      if (parseNumber(v('act_energy')) === null) out.push('Give the activation energy as a number, like 0.39.');
      if (!v('act_energy_unit')) out.push('Give the unit of the activation energy.');
      const [low, high] = typedRange(draft);
      if ((low === null) !== (high === null)) out.push('Give both ends of the temperature range, or neither.');
      else if (low !== null && high !== null && !(low < high)) out.push('The lowest temperature must be below the highest.');
      if ((v('pre_exp_pm') || v('act_energy_pm')) && !v('meaning')) out.push('Say what the ± are.');
    }
    if (givesPoints(draft)) {
      const { rows } = pointRows(v('points'));
      if (rows.length < 2) out.push('Paste at least two rows of points.');
      if (!v('y_unit')) out.push('Give the unit of y.');
      if ((rows[0]?.length ?? 0) > 2) {
        if (!v('error_bars')) out.push('Say what the error bar columns hold.');
        if (!v('meaning')) out.push('Say what the error bars are.');
      }
    }
    if (draft.form === FORM.both && v('fit_choice') && !LET_HTM_DECIDE.test(v('fit_choice')) && !v('fit_note')) {
      out.push('Say why that fit.');
    }
  }
  if (step === 3) {
    if (v('material') === OTHER_MATERIAL && !v('notes')) out.push('Describe the material in the notes: composition, and its name in the paper.');
    if (v('orcid') && !/^(https:\/\/orcid\.org\/)?\d{4}-\d{4}-\d{4}-\d{3}[\dX]$/.test(v('orcid'))) out.push('An ORCID looks like 0000-0002-1825-0097.');
  }
  return out;
}

// ---- the preview ----

const X_AXES: { [label: string]: (x: number) => number } = {
  'T (K)': (x) => x,
  'T (°C)': (x) => x + 273.15,
  '1000/T (1/K)': (x) => 1000 / x,
  '10000/T (1/K)': (x) => 10000 / x,
  '1/T (1/K)': (x) => 1 / x
};
const Y_SCALES: { [label: string]: (y: number) => number } = {
  'the value': (y) => y,
  'ln(value)': (y) => Math.exp(y),
  'log10(value)': (y) => 10 ** y
};

export interface Preview {
  /** the typed law, in the unit of the database and eV */
  law: (LawValues & { range: [number, number] }) | null;
  points: { T: number[]; y: number[] } | null;
  /** why something typed is not drawn */
  notes: string[];
}

/** The typed values in the units of the plot, when the wizard knows their units.
 * The bot converts any unit pint reads: one the wizard does not know is only not drawn. */
export function preview(draft: Draft, data: ContributeData, properties: PropertyInfo[]): Preview {
  const out: Preview = { law: null, points: null, notes: [] };
  const property = propertyOf(draft, properties);
  const units = unitsOf(data, property?.id, lawOf(draft, property));
  const v = (id: string) => (draft[id] ?? '').trim();
  if (givesLaw(draft)) {
    const pre = parseNumber(v('pre_exp'));
    const E = parseNumber(v('act_energy'));
    const factor = unitFactor(units, v('pre_exp_unit'));
    const eV = unitFactor(data.energy_units, v('act_energy_unit'));
    if (pre !== null && E !== null) {
      if (factor === null && v('pre_exp_unit')) out.notes.push(`The preview does not know the unit ${v('pre_exp_unit')}: the bot will convert it.`);
      if (eV === null && v('act_energy_unit')) out.notes.push(`The preview does not know the unit ${v('act_energy_unit')}: the bot will convert it.`);
      if (factor !== null && eV !== null) {
        const toK = v('t_unit') === '°C' ? (t: number) => t + 273.15 : (t: number) => t;
        const [low, high] = typedRange(draft);
        const range: [number, number] = low !== null && high !== null && low < high ? [toK(low), toK(high)] : [300, 1300];
        if (low === null) out.notes.push('Without a range, the law is drawn from 300 K to 1300 K.');
        out.law = { preExp: pre * factor, energy: E * eV, range };
      }
    }
  }
  if (givesPoints(draft)) {
    const { rows } = pointRows(v('points'));
    const factor = unitFactor(units, v('y_unit'));
    const xOf = X_AXES[v('x_axis') || 'T (K)'];
    const yOf = Y_SCALES[v('y_scale') || 'the value'];
    if (rows.length && factor === null && v('y_unit')) out.notes.push(`The preview does not know the unit ${v('y_unit')}: the bot will convert it.`);
    if (rows.length && factor !== null && xOf && yOf) {
      const T: number[] = [];
      const y: number[] = [];
      for (const row of rows) {
        const t = xOf(row[0]!);
        const value = yOf(row[1]!) * factor;
        if (Number.isFinite(t) && t > 0 && Number.isFinite(value) && value > 0) {
          T.push(t);
          y.push(value);
        }
      }
      out.points = { T, y };
    }
  }
  // the law and the points often have the same unit: its note is said once (the page lists them by their text)
  out.notes = [...new Set(out.notes)];
  return out;
}

// ---- the issue ----

/** Where the wizard is opened from: the explorer, a record, the coverage map */
export function fromAddress(search: string, data: ContributeData, site: SiteData): Draft {
  const query = new URLSearchParams(search);
  const draft: Draft = {};
  const property = site.properties.find((p) => p.id === query.get('property'));
  if (property) {
    draft.property = property.form_label;
    const law = property.laws.find((l) => String(l.id) === query.get('law'));
    if (property.laws.length > 1 && law) draft.law = law.form_label;
  }
  const doi = query.get('doi');
  if (doi) draft.doi = doi;
  const material = query.get('material');
  if (material && data.fields.material?.options?.includes(material)) draft.material = material;
  const isotope = query.get('isotope') as Isotope | null;
  if (isotope && ['H', 'D', 'T'].includes(isotope)) draft.isotope = isotope;
  const method = query.get('method');
  if (method && data.fields.method?.options?.includes(method)) draft.method = method;
  return draft;
}

/** The address of the wizard, from the explorer or a record */
export function wizardAddress(start: { property?: Property; law?: Law; material?: string; isotope?: Isotope; doi?: string; method?: string }): string {
  const query = Object.entries(start)
    .filter(([, value]) => value !== undefined && value !== null && value !== '')
    .map(([name, value]) => `${name}=${encodeURIComponent(String(value))}`);
  return query.length ? `?${query.join('&')}` : '';
}

/** The fields as the form takes them: the law of a property without one, and nothing empty */
export function fields(draft: Draft, properties: PropertyInfo[]): Draft {
  const out: Draft = {};
  const property = propertyOf(draft, properties);
  for (const [id, value] of Object.entries(draft)) if (value.trim()) out[id] = value.trim();
  if (property && property.laws.length === 1) out.law = LAW_NA;
  if (out.doi) out.doi = cleanDoi(out.doi);
  if (!givesLaw(draft)) for (const id of ['pre_exp', 'pre_exp_unit', 'act_energy', 'act_energy_unit', 'pre_exp_pm', 'act_energy_pm', 't_min', 't_max', 't_unit']) delete out[id];
  if (!givesPoints(draft)) for (const id of ['points', 'x_axis', 'y_scale', 'y_unit', 'error_bars', 'digitised_from']) delete out[id];
  if (draft.form !== FORM.both) for (const id of ['fit_choice', 'fit_note']) delete out[id];
  return out;
}

export function title(draft: Draft, site: SiteData, found: Paper | null): string {
  const property = propertyOf(draft, site.properties);
  const material = draft.material === OTHER_MATERIAL ? 'a new material' : (site.materials[draft.material ?? '']?.name ?? draft.material);
  const who = found?.authors[0]?.split(' ').at(-1);
  const what = [material, property?.label.toLowerCase(), draft.isotope].filter(Boolean).join(' ');
  return `New record: ${what}${who ? ` (${who}${found?.authors.length && found.authors.length > 1 ? ' et al.' : ''} ${found?.year ?? ''})`.replace(' )', ')') : ''}`;
}

/** GitHub refuses longer addresses */
export const MAX_ADDRESS = 8000;

/** The issue form filled in, and whether the points had to stay out of it */
export function issueAddress(repository: string, data: ContributeData, values: Draft, issueTitle: string): { href: string; pointsLeftOut: boolean } {
  const address = (v: Draft) =>
    `${repository}/issues/new?` +
    Object.entries({ template: data.template, title: issueTitle, ...v })
      .map(([name, value]) => `${name}=${encodeURIComponent(value)}`)
      .join('&');
  const href = address(values);
  if (href.length <= MAX_ADDRESS || !values.points) return { href, pointsLeftOut: false };
  const { points: _, ...rest } = values;
  return { href: address(rest), pointsLeftOut: true };
}
