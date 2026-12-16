import type { Entry } from './data/entries.ts';
import type { PropertyInfo } from './data/types.ts';

const SPECIES = { H: 'hydrogen', D: 'deuterium', T: 'tritium' };

/** e.g. "Diffusivity of hydrogen in Tungsten, Frauenfelder 1969" */
export function title(entry: Entry, property: PropertyInfo): string {
  return `${property.form_label} of ${SPECIES[entry.record.isotope]} in ${entry.material}, ${entry.label}`;
}

/** The schema.org description of a record, read by search engines. "<" is
 * escaped: a title of a paper must not close the script element. */
export function jsonLd(entry: Entry, property: PropertyInfo, url: string, version: string): string {
  const doi = entry.record.source.doi ?? entry.source.doi;
  return JSON.stringify({
    '@context': 'https://schema.org',
    '@type': 'Dataset',
    identifier: entry.id,
    name: title(entry, property),
    description: `${property.form_label} record of H-Transport Materials, as published in ${entry.source.title}`,
    isBasedOn: doi ? `https://doi.org/${doi}` : undefined,
    license: 'https://creativecommons.org/licenses/by/4.0/',
    version,
    url
  }).replaceAll('<', '\\u003c');
}
