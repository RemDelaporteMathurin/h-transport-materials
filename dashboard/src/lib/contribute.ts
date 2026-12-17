import type { Filters } from './filters.ts';
import type { PropertyInfo } from './data/types.ts';

type Fields = { [field: string]: string | null | undefined };
/** data/prefill.json: for each record, what its two issue forms start with */
export interface Prefill {
  [id: string]: { new: Fields; change: Fields };
}

/** A GitHub issue form of the repository, filled in through its address */
export function issueForm(repository: string, template: string, title: string, fields: Fields = {}): string {
  const query = Object.entries({ template, title, ...fields })
    .filter(([, value]) => value)
    .map(([name, value]) => `${name}=${encodeURIComponent(value!)}`);
  return `${repository}/issues/new?${query.join('&')}`;
}

/** The form for a new record, with what the filters say of it */
export function newRecord(repository: string, filters: Filters, property: PropertyInfo): string {
  const only = (list: string[]) => (list.length === 1 ? list[0] : null);
  return issueForm(repository, 'new-record.yml', 'New record: ', {
    property: property.form_label,
    law: property.laws.find((l) => l.id === filters.law)?.form_label,
    material: only(filters.materials),
    isotope: only(filters.isotopes)
  });
}
