// The records the explorer shows, as files: JSON in the format of the
// database (htm.load reads it), and CSV for a spreadsheet. Values are copied
// from the database, never recomputed.
import type { Entry } from './data/entries.ts';
import type { Database } from './data/types.ts';

export interface Selection {
  /** the address of the view, to find the same records again */
  view: string;
  /** the database they come from: a release, or "main" */
  version: string;
}

/** The database cut down to the records shown, with their sources and materials */
export function selectionJson(db: Database, shown: Entry[], selection: Selection): string {
  const ids = new Set(shown.map((e) => e.id));
  const records = db.records.filter((r) => ids.has(r.id));
  const sources = new Set(shown.map((e) => e.source.key));
  const materials = new Set(records.map((r) => r.material));
  return JSON.stringify(
    {
      ...db,
      selection: { view: selection.view, version: selection.version, records: records.length },
      records,
      sources: db.sources.filter((s) => sources.has(s.key)),
      materials: db.materials.filter((m) => materials.has(m.id))
    },
    null,
    1
  );
}

function cell(value: string | number | null | undefined): string {
  if (value === null || value === undefined) return '';
  const text = String(value);
  return /[",\n\r]/.test(text) ? `"${text.replaceAll('"', '""')}"` : text;
}

/** One row per record, its law in SI units; data points are left to the JSON */
export function selectionCsv(shown: Entry[], selection: Selection, recordPage: (e: Entry) => string): string {
  const n = shown[0]?.record.normalized;
  const unit = n ? ('pre_exp' in n && n.pre_exp ? n.pre_exp.unit : 'value' in n && n.value ? n.value.unit : '') : '';
  const header = [
    'id',
    'property',
    'law',
    'material',
    'isotope',
    'source',
    'year',
    'doi',
    `pre_exponential (${unit})`,
    'activation_energy (eV)',
    'T_min (K)',
    'T_max (K)',
    'reported_as',
    'record_page'
  ];
  const rows = shown.map((e) => [
    e.id,
    e.record.property,
    e.record.law ?? '',
    e.material,
    e.record.isotope,
    e.label,
    e.source.year,
    e.source.doi,
    e.preExp,
    e.energy,
    e.range?.[0],
    e.range?.[1],
    e.record.reported.form,
    recordPage(e)
  ]);
  return [
    `# H-Transport Materials, database ${selection.version}: ${shown.length} records`,
    `# view: ${selection.view}`,
    '# the law of each record is pre_exponential * exp(-activation_energy / (k_B T)); a single value has a zero energy',
    '# the data points of the records are in the JSON export',
    header.map(cell).join(','),
    ...rows.map((row) => row.map(cell).join(','))
  ].join('\r\n');
}

/** e.g. htm-diffusivity-tungsten-2026.2.json; materials past three are not named */
export function fileName(property: string, materials: string[], version: string, extension: 'json' | 'csv'): string {
  const named = materials.length && materials.length <= 3 ? materials : [];
  return ['htm', property, ...named, version].join('-').replace(/[^\w.-]+/g, '_') + `.${extension}`;
}
