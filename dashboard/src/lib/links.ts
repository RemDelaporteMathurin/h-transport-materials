import { resolve } from '$app/paths';

/** Address of a file of the site that the dashboard does not build: the
 * databases, the record files, the documentation. Links to pages need
 * rel="external", since the dashboard's router does not know them. */
export function siteFile(path: string): string {
  return `${resolve('/')}${__FOLDER__ ? '../' : ''}${path}`;
}
