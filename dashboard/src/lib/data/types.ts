import type { Record as StoredRecord } from './schema/record';
import type { Material } from './schema/material';
import type { Source } from './schema/source';

export type { Material, Source, StoredRecord };
export type Property = StoredRecord['property'];
export type Law = NonNullable<StoredRecord['law']> | null;
export type Isotope = StoredRecord['isotope'];
export type Status = StoredRecord['curation']['status'];

interface Value<T = number> {
  value: T;
  unit: string;
}
interface FittedLaw {
  pre_exp: Value;
  act_energy: Value;
}

/** The values in HTM's units, added by records/build.py. The schemas of the
 * site do not detail this block: tests/unit/database.test.ts checks that the
 * whole database has this shape. */
export type Normalized =
  | { selected: 'constant'; value: Value; temperature: Value }
  | (FittedLaw & {
      selected: 'reported' | 'derived' | 'htm_refit' | 'author_fit';
      range: Value<[number, number]> | null;
      points?: { T: Value<number[]>; y: Value<number[]> };
      htm_refit?: FittedLaw & { rvalue: number };
      author_fit?: FittedLaw;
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
  records: number;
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

/** data/dashboard.json, written by dashboard_data in pages/build.py */
export interface SiteData {
  site: string;
  repository: string;
  shown: { version: string; ref: string; counts: Counts };
  dev: { version: string; ref: string; added: string[]; changed: string[]; removed: string[] } | null;
  versions: { version: string; counts: Counts }[];
  properties: PropertyInfo[];
  material_groups: string[];
  materials: { [id: string]: { name: string; group: string } };
}
