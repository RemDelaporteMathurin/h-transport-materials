import type { Record as StoredRecord } from './schema/record';
import type { Material } from './schema/material';
import type { Source } from './schema/source';

export type { Material, Source, StoredRecord };
export type Property = StoredRecord['property'];
export type Law = NonNullable<StoredRecord['law']> | null;
export type Isotope = StoredRecord['isotope'];
export type Deprecation = NonNullable<StoredRecord['curation']['deprecated']>;

interface Value<T = number> {
  value: T;
  unit: string;
}
interface FittedLaw {
  pre_exp: Value;
  act_energy: Value;
}

/** The two ends of a printed uncertainty, in HTM's units */
export interface Interval<T = number> {
  low: T;
  high: T;
  unit: string;
  /** as in the records: std, ci95, not_stated... */
  meaning: string;
}
/** Uncertainties of a printed law; those of "law" are factors on its value */
export type Uncertainties = { [of in 'pre_exp' | 'act_energy' | 'value' | 'law']?: Interval };

/** How well the points determine HTM's fit. Databases released before the
 * record format 0.4.0 do not have it, nor any uncertainty. */
export interface FitStatistics {
  n: number;
  ln_pre_exp_std_error: number;
  act_energy_std_error: Value;
  correlation: number;
  residual_std: number;
  t95: number;
}

/** The values in HTM's units, added by records/build.py. The schemas of the
 * site do not detail this block: tests/unit/database.test.ts checks that the
 * whole database has this shape. */
export type Normalized =
  | { selected: 'constant'; value: Value; temperature: Value; uncertainty?: Uncertainties }
  | (FittedLaw & {
      selected: 'reported' | 'derived' | 'htm_refit' | 'author_fit';
      range: Value<[number, number]> | null;
      /** null for the end of an error bar that the paper does not give */
      points?: { T: Value<number[]>; y: Value<number[]>; y_error?: Interval<(number | null)[]> };
      htm_refit?: FittedLaw & { rvalue: number; statistics?: FitStatistics };
      author_fit?: FittedLaw & { uncertainty?: Uncertainties };
      uncertainty?: Uncertainties;
      fit_discrepancy?: { max_relative: number; at_T: Value };
    });

/** A record of the compiled database */
export type BuiltRecord = StoredRecord & {
  source: { key: string };
  normalized: Normalized;
  htm_assumptions?: { op: string; rationale: string }[];
};

export interface Database {
  schema_version: string;
  data_version: string;
  records: BuiltRecord[];
  sources: Source[];
  materials: Material[];
}

export interface Counts {
  /** without the deprecated ones, counted apart */
  records: number;
  deprecated?: number;
  materials: number;
  sources: number;
  with_points: number;
  status: { [status: string]: number };
  property: { [property: string]: number };
}

export interface LawInfo {
  id: Law;
  label: string | null;
  unit: string;
  form_label: string;
  /** the units a reader's own data can be given in, the first that of the plot;
   * a value in one of them times its factor is in the unit of the database */
  input_units: { label: string; factor: number }[];
}

export interface PropertyInfo {
  id: Property;
  label: string;
  symbol: string;
  subscript: string;
  python: string;
  form_label: string;
  laws: LawInfo[];
}

/** A field of the new-record issue form, as data/contribute.json gives it */
export interface FormField {
  type: 'input' | 'textarea' | 'dropdown' | 'checkboxes';
  label: string;
  required: boolean;
  description?: string;
  placeholder?: string;
  options?: string[];
}
/** A unit as typed in the form, with its factor to the unit of the database */
export interface UnitFactor {
  label: string;
  factor: number;
}
/** What a unit of a value needs to be converted, besides the unit: the temperature and
 * pressure of a volume of gas, the density of the material (per unit mass), or its
 * density and molar mass (atomic fraction) */
export type UnitNeed = 'gas' | 'mass' | 'fraction';
export interface ValueUnit extends UnitFactor {
  needs: UnitNeed[];
  /** gas: the factor for each option of the gas_reference field */
  by_reference?: { [option: string]: number };
  /** false: converted, but left out of the list of suggestions */
  suggested?: boolean;
}
/** What the transformations take from HTM: null when the contributor has to give it */
export interface MaterialConversion {
  /** g/cm^3 */
  density: number | null;
  /** g/mol */
  molar_mass: number | null;
  /** whether the bot converts an atomic fraction in this material */
  fraction: boolean;
  /** what it is called, the name shown first */
  names: string[];
  /** what the identifiers of its records start with */
  code: string;
}
/** data/contribute.json, written by contribution in pages/build.py */
export interface ContributeData {
  template: string;
  title: string;
  fields: { [id: string]: FormField };
  units: { property: Property; law: Law; units: ValueUnit[] }[];
  /** factors to eV; K is E / k_B */
  energy_units: UnitFactor[];
  materials: { [id: string]: MaterialConversion };
  /** kinds of a material HTM does not have: the chemical formula each takes, if any */
  material_kinds: { [kind: string]: 'element' | 'compound' | null };
  /** g/mol */
  atomic_weights: { [element: string]: number };
  /** factors to g/cm^3 and g/mol */
  density_units: UnitFactor[];
  molar_mass_units: UnitFactor[];
}

/** data/dashboard.json, written by dashboard_data in pages/build.py */
export interface SiteData {
  site: string;
  repository: string;
  shown: { version: string; ref: string; counts: Counts };
  dev: {
    version: string;
    ref: string;
    added: string[];
    changed: string[];
    removed: string[];
    /** absent from sites built before the statistics page */
    counts?: Counts;
  } | null;
  versions: { version: string; counts: Counts }[];
  properties: PropertyInfo[];
  material_groups: string[];
  materials: { [id: string]: { name: string; group: string } };
}
