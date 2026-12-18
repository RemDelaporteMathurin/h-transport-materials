import type { Entry } from './data/entries.ts';
import type { Filters } from './filters.ts';
import { wizardAddress } from './wizard.ts';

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

/** The address of the contribution wizard, after /contribute/, with what the filters say of the record */
export function newRecord(filters: Filters): string {
  const only = <T>(list: T[]) => (list.length === 1 ? list[0] : undefined);
  return wizardAddress({ property: filters.property, law: filters.law ?? undefined, material: only(filters.materials), isotope: only(filters.isotopes) });
}

/** The wizard, for another record from the paper of this one */
export function fromSamePaper(entry: Entry): string {
  const r = entry.record;
  return wizardAddress({ doi: entry.source.doi ?? undefined, property: r.property, law: r.law ?? undefined, material: r.material, isotope: r.isotope, method: r.method });
}
