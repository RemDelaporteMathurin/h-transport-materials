// The contribution wizard: it helps fill the new-record issue form of the
// repository, then opens it filled in. The bot reads the issue as it reads any
// other: the wizard writes no record itself. What it checks mirrors the bot
// (h_transport_materials/records/contribute.py), which has the last word.
import type { Law as LawValues } from './arrhenius.ts';
import type { ContributeData, Isotope, Law, MaterialConversion, Property, PropertyInfo, SiteData, UnitFactor, UnitNeed, ValueUnit } from './data/types.ts';
import { readTable } from './overlay.ts';

/** Field id of the issue form -> what was typed or chosen, as the form writes it */
export type Draft = { [field: string]: string };

export const STEPS = ['The paper', 'What it measures', 'The values', 'Sample and notes', 'Check and send'] as const;

export const OTHER_MATERIAL = 'not in this list (describe it below)';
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

/** A unit whatever the way it is written: m³(STP)/m/s/√Pa and m^3(STP) m^-1 s^-1 Pa^-0.5
 * give the same text. It is only compared with the units the wizard offers: the bot reads them */
export function unitKey(text: string): string {
  const s = text
    .trim()
    .replace(/[−–‒]/g, '-')
    .replace(/[⁰¹²³⁴⁵⁶⁷⁸⁹⁻⁺]+(?:[·.][⁰¹²³⁴⁵⁶⁷⁸⁹]+)?/g, (run) => '^' + [...run].map((c) => SUPERSCRIPTS[c] ?? '.').join(''))
    .toLowerCase()
    // a volume of gas and an atomic fraction are units of their own
    .replace(/(c?m)\^?3\s*(?:\(\s*(?:stp|ntp)\s*\)|(?:stp|ntp)\b)/g, ' $1stp ')
    .replace(/\bcc\s*(?:\(\s*(?:stp|ntp)\s*\)|(?:stp|ntp)\b)/g, ' cmstp ')
    .replace(/\bat(?:om(?:ic)?)?\.?\s*%/g, ' atpercent ')
    .replace(/\bat(?:om(?:ic)?)?\.?\s*ppm\b/g, ' appm ')
    .replace(/\bat(?:om(?:ic)?)?\.?\s*fr(?:action\b|\b\.?)/g, ' atfr ')
    .replace(/(^|[^a-z])[hdt]\/m(?![a-z])/g, '$1 hperm ')
    .replace(/(?:√|\bsqrt)\s*(?:\(\s*([a-z]+)\s*\)|([a-z]+))/g, (_, a, b) => `${a ?? b}^0.5`)
    .replace(/\^\(([^()]*)\)/g, '^$1');
  const powers = new Map<string, number>();
  const token = /\s*([/*·⋅]?)\s*(?:(\()|(\))|([a-z]+)(?:\^?(-?\d+(?:\.\d+)?)(?:\/(\d+)(?![\w^]))?)?|1(?![\d.]))/y;
  const signs = [1];
  let end = 0;
  while (s.slice(end).trim()) {
    token.lastIndex = end;
    const m = token.exec(s);
    if (!m) return text.replace(/\s+/g, '').toLowerCase();
    end = token.lastIndex;
    const sign = signs.at(-1)! * (m[1] === '/' ? -1 : 1);
    if (m[2]) signs.push(sign);
    else if (m[3] && signs.length > 1) signs.pop();
    else if (m[4]) powers.set(m[4], (powers.get(m[4]) ?? 0) + (sign * Number(m[5] ?? 1)) / Number(m[6] ?? 1));
  }
  return [...powers]
    .filter(([, power]) => power)
    .map(([name, power]) => `${name}^${power}`)
    .sort()
    .join(' ');
}
const findUnit = <T extends UnitFactor>(units: T[], typed: string): T | undefined => units.find((u) => unitKey(u.label) === unitKey(typed));
export const unitFactor = (units: UnitFactor[], typed: string): number | null => findUnit(units, typed)?.factor ?? null;

/** '8.9 g/cm³' in the unit of the factors, or null */
export function typedQuantity(text: string, units: UnitFactor[]): number | null {
  const m = text.trim().match(/^([-+−\d.,]+(?:\s*[x×·*]\s*10\^?[-+−⁻⁰¹²³⁴⁵⁶⁷⁸⁹\d]+|[eE][-+]?\d+)?)\s*([A-Za-z].*)$/);
  const value = m && parseNumber(m[1]!);
  const factor = m && unitFactor(units, m[2]!);
  return value && value > 0 && factor ? value * factor : null;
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
export function unitsOf(data: ContributeData, property: Property | undefined, law: Law | undefined): ValueUnit[] {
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

// ---- a material that HTM does not have ----

export const isNewMaterial = (draft: Draft): boolean => draft.material === OTHER_MATERIAL;
const MATERIAL_FIELDS = ['material_name', 'material_kind', 'material_formula', 'material_description', 'material_code'];

/** A name without case, spaces and punctuation (contribute._name_key) */
const nameKey = (name: string) => name.normalize('NFKC').toLowerCase().replace(/[^\p{L}\p{N}]/gu, '');

/** The material of HTM with the name typed, whatever its case and punctuation */
export function knownMaterial(draft: Draft, data: ContributeData): { id: string; name: string } | null {
  const key = nameKey(draft.material_name ?? '');
  if (!isNewMaterial(draft) || !key) return null;
  const found = Object.entries(data.materials).find(([, m]) => m.names.some((n) => nameKey(n) === key));
  return found ? { id: found[0], name: found[1].names[0]! } : null;
}

/** The formula of a new material without spaces, and its elements. null when it cannot be read */
function formulaOf(draft: Draft, data: ContributeData): { formula: string; elements: string[] } | null {
  const formula = (draft.material_formula ?? '').normalize('NFKC').replace(/\s+/g, '');
  if (!/^(?:[A-Z][a-z]?(?:\d+(?:\.\d+)?)?)+$/.test(formula)) return null;
  const elements = [...formula.matchAll(/[A-Z][a-z]?/g)].map((m) => m[0]);
  if (elements.some((e) => !(e in data.atomic_weights)) || /[A-Za-z](?:0+(?:\.0+)?)(?![\d.])/.test(formula)) return null;
  return { formula, elements };
}

/** The code the bot gives a new material: the one typed, else the formula, else the name in one word */
export function materialCode(draft: Draft, data: ContributeData): string {
  const typed = draft.material_code?.trim();
  if (typed) return typed;
  const read = data.material_kinds[draft.material_kind ?? ''] ? formulaOf(draft, data) : null;
  if (read && !read.formula.includes('.')) return read.formula;
  const words = (draft.material_name ?? '').normalize('NFKD').match(/[A-Za-z0-9]+/g) ?? [];
  return words.map((w) => w[0]!.toUpperCase() + w.slice(1)).join('');
}

/** What is missing or wrong in the description of a new material: the bot has the last word */
function materialProblems(draft: Draft, data: ContributeData): string[] {
  const out: string[] = [];
  const v = (id: string) => (draft[id] ?? '').trim();
  if (!v('material_name')) out.push('Give the name of the material.');
  else if (v('material_name').length > 60 || !/[A-Za-z0-9]/.test(v('material_name').normalize('NFKD'))) {
    out.push('Give a name of at most 60 characters, with latin letters.');
  }
  const kind = v('material_kind');
  if (!kind) return [...out, 'Choose the kind of material.'];
  const takes = data.material_kinds[kind];
  const typed = takes ? v('material_formula') : '';
  const read = typed ? formulaOf(draft, data) : null;
  if (typed && !read) out.push('Give the chemical formula like Er2O3, without brackets.');
  else if (read && takes === 'element' && read.formula !== read.elements[0]) out.push('Give the symbol of one element, or describe the mixture instead.');
  if (!typed && kind === 'pure metal') out.push('Give the symbol of the metal, like Hf.');
  else if (!typed && !v('material_description')) out.push(takes ? 'Give the chemical formula or a description of the material.' : 'Describe the material: its composition as printed, in wt.% or at.%.');
  if (v('material_code') && !/^[A-Za-z0-9]{1,20}$/.test(v('material_code'))) out.push('The short code can only have letters and digits, at most 20.');
  const code = materialCode(draft, data).toLowerCase();
  const taken = Object.values(data.materials).find((m) => m.code.toLowerCase() === code);
  if (taken && !out.length) out.push(`${materialCode(draft, data)} is the short code of ${taken.names[0]}: choose it in the list if it is your material, or give another code.`);
  return out;
}

/** What the conversions take from the material: of a new one, what its formula gives */
export function materialOf(draft: Draft, data: ContributeData): Pick<MaterialConversion, 'density' | 'molar_mass' | 'fraction'> | undefined {
  if (!isNewMaterial(draft)) return data.materials[draft.material ?? ''];
  const known = knownMaterial(draft, data);
  if (known) return data.materials[known.id];
  const takes = data.material_kinds[draft.material_kind ?? ''];
  const read = takes ? formulaOf(draft, data) : null;
  const weight = read && takes === 'element' ? (data.atomic_weights[read.formula] ?? null) : null;
  return { density: null, molar_mass: weight, fraction: !(read && takes === 'compound') };
}

/** What the units typed need to be converted. unknown: the wizard does not know one of
 * them, so it cannot tell; the bot will */
export function conversion(draft: Draft, data: ContributeData, properties: PropertyInfo[]): { needs: Set<UnitNeed>; unknown: boolean } {
  const property = propertyOf(draft, properties);
  const units = unitsOf(data, property?.id, lawOf(draft, property));
  const typed = [givesLaw(draft) && draft.pre_exp_unit, givesPoints(draft) && draft.y_unit].filter((u): u is string => Boolean(u && u.trim()));
  const found = typed.map((u) => findUnit(units, u));
  return { needs: new Set(found.flatMap((u) => u?.needs ?? [])), unknown: found.some((u) => !u) };
}
/** The fields of the form that say how to convert, and the needs that ask for them */
const CONVERSION_FIELDS: { [id: string]: UnitNeed[] } = {
  gas_reference: ['gas'],
  density: ['mass', 'fraction'],
  molar_mass: ['fraction'],
  conversion_source: ['mass', 'fraction']
};
/** Whether a field that says how to convert is asked for */
export const asksFor = (id: string, needs: Set<UnitNeed>): boolean => CONVERSION_FIELDS[id]!.some((n) => needs.has(n));

/** The density (g/cm³) and molar mass (g/mol) to convert with: those typed, else HTM's */
function ofMaterial(draft: Draft, data: ContributeData): { density: number | null; molarMass: number | null } {
  const known = materialOf(draft, data);
  const typed = (id: string, units: UnitFactor[], otherwise: number | null | undefined) =>
    draft[id]?.trim() ? typedQuantity(draft[id]!, units) : (otherwise ?? null);
  return {
    density: typed('density', data.density_units, known?.density),
    molarMass: typed('molar_mass', data.molar_mass_units, known?.molar_mass)
  };
}
/** The factor of a value typed in a unit to the unit of the database. null when something is missing */
function valueFactor(unit: ValueUnit, draft: Draft, data: ContributeData): number | null {
  let factor = unit.by_reference?.[draft.gas_reference ?? ''] ?? unit.factor;
  const { density, molarMass } = ofMaterial(draft, data);
  if (unit.needs.includes('mass') || unit.needs.includes('fraction')) {
    if (density === null) return null;
    factor *= density;
  }
  if (unit.needs.includes('fraction')) {
    if (molarMass === null) return null;
    factor /= molarMass;
  }
  return factor;
}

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
    else if (isNewMaterial(draft)) {
      const known = knownMaterial(draft, data);
      if (known) out.push(`HTM has this material: choose ${known.name} in the list.`);
      else out.push(...materialProblems(draft, data));
    }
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
    const { needs } = conversion(draft, data, properties);
    const known = materialOf(draft, data);
    if (needs.has('gas') && !v('gas_reference')) out.push('Say at which temperature and pressure the volume of gas is measured.');
    if (needs.has('fraction') && known && !known.fraction) {
      out.push('An atomic fraction in this material can be per atom or per formula unit: open an issue, and a maintainer writes the record.');
    } else if (needs.has('mass') || needs.has('fraction')) {
      const starts = (id: string) => /^[-+−]?[\d.,]+.*[A-Za-z]/.test(v(id));
      if (v('density') ? !starts('density') : !known?.density) out.push('Give the density of the material with its unit, like 8.9 g/cm^3.');
      if (needs.has('fraction') && (v('molar_mass') ? !starts('molar_mass') : !known?.molar_mass)) {
        out.push('Give the molar mass of the material with its unit, like 58.69 g/mol.');
      }
      if ((v('density') || (needs.has('fraction') && v('molar_mass'))) && !v('conversion_source')) {
        out.push('Say where the density and molar mass come from.');
      }
    }
    if (draft.form === FORM.both && v('fit_choice') && !LET_HTM_DECIDE.test(v('fit_choice')) && !v('fit_note')) {
      out.push('Say why that fit.');
    }
  }
  if (step === 3) {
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
  /** the factor of the unit of a value, and why there is none */
  const factorOf = (typed: string): number | null => {
    if (!typed) return null;
    const unit = findUnit(units, typed);
    const factor = unit ? valueFactor(unit, draft, data) : null;
    if (!unit) out.notes.push(`The preview does not know the unit ${typed}: the bot will convert it.`);
    else if (factor === null) out.notes.push(`The preview needs the density${unit.needs.includes('fraction') ? ' and the molar mass' : ''} of the material to convert ${typed}.`);
    return factor;
  };
  if (givesLaw(draft)) {
    const pre = parseNumber(v('pre_exp'));
    const E = parseNumber(v('act_energy'));
    const eV = unitFactor(data.energy_units, v('act_energy_unit'));
    if (pre !== null && E !== null) {
      const factor = factorOf(v('pre_exp_unit'));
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
    const factor = rows.length ? factorOf(v('y_unit')) : null;
    const xOf = X_AXES[v('x_axis') || 'T (K)'];
    const yOf = Y_SCALES[v('y_scale') || 'the value'];
    if (factor !== null && xOf && yOf) {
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
export function fields(draft: Draft, data: ContributeData, properties: PropertyInfo[]): Draft {
  const out: Draft = {};
  const property = propertyOf(draft, properties);
  for (const [id, value] of Object.entries(draft)) if (value.trim()) out[id] = value.trim();
  if (property && property.laws.length === 1) out.law = LAW_NA;
  if (out.doi) out.doi = cleanDoi(out.doi);
  if (!givesLaw(draft)) for (const id of ['pre_exp', 'pre_exp_unit', 'act_energy', 'act_energy_unit', 'pre_exp_pm', 'act_energy_pm', 't_min', 't_max', 't_unit']) delete out[id];
  if (!givesPoints(draft)) for (const id of ['points', 'x_axis', 'y_scale', 'y_unit', 'error_bars', 'digitised_from']) delete out[id];
  if (draft.form !== FORM.both) for (const id of ['fit_choice', 'fit_note']) delete out[id];
  if (!isNewMaterial(draft)) for (const id of MATERIAL_FIELDS) delete out[id];
  else if (!data.material_kinds[draft.material_kind ?? '']) delete out.material_formula;
  const { needs, unknown } = conversion(draft, data, properties);
  if (!unknown) for (const id of Object.keys(CONVERSION_FIELDS)) if (!asksFor(id, needs)) delete out[id];
  return out;
}

export function title(draft: Draft, site: SiteData, found: Paper | null): string {
  const property = propertyOf(draft, site.properties);
  const material = isNewMaterial(draft) ? draft.material_name?.trim() : (site.materials[draft.material ?? '']?.name ?? draft.material);
  const who = found?.authors[0]?.split(' ').at(-1);
  const what = [material, property?.label.toLowerCase(), draft.isotope].filter(Boolean).join(' ');
  return `New record: ${what}${who ? ` (${who}${found?.authors.length && found.authors.length > 1 ? ' et al.' : ''} ${found?.year ?? ''})`.replace(' )', ')') : ''}`;
}

/** The start of another record from the same paper: what it measured and its values are asked again */
export function samePaper(draft: Draft): Draft {
  const kept = ['doi', 'material', ...MATERIAL_FIELDS, 'isotope', 'method', 'sample_form', 'sample_purity', 'sample_surface', 'orcid'];
  return { ...NEW_DRAFT, ...Object.fromEntries(kept.filter((id) => draft[id]).map((id) => [id, draft[id]!])) };
}
export const NEW_DRAFT: Draft = { method: 'unknown', t_unit: 'K', x_axis: 'T (K)', y_scale: 'the value' };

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
