import { mean } from './arrhenius.ts';
import { assignSlots, groups, type Colouring, type Group } from './colours.ts';
import { entries as toEntries, type Entry } from './data/entries.ts';
import { loadDatabase, loadMain } from './data/load.ts';
import type { Property, SiteData } from './data/types.ts';
import { everything, format, matches, parse, reveal, type Filters } from './filters.ts';

const STATUSES = ['draft', 'verified', 'disputed'];
const STORED = 'htm-explorer';

/** How a record of the database shown compares with the other one */
export type Difference = 'added' | 'changed' | 'removed';

/** The state of the explorer: the filters, and all that follows from them */
export class Explorer {
  readonly site: SiteData;
  filters: Filters;
  /** set when the main branch could not be loaded */
  mainError = $state(false);

  #release: Entry[];
  #main: Entry[] | null;
  /** the colours given so far, kept when the records shown change */
  #slots = new Map<Colouring, Map<string, number>>();

  private constructor(site: SiteData, release: Entry[]) {
    this.site = site;
    this.#release = $state.raw(release);
    this.#main = $state.raw(null);
    this.filters = $state(everything('diffusivity', site.properties));
  }

  static async load(site: SiteData): Promise<Explorer> {
    return new Explorer(site, toEntries(await loadDatabase(), site));
  }

  /** the main branch is asked for and not there yet */
  loading = $derived.by(() => this.filters.main && !this.#main);
  entries = $derived.by(() => (this.filters.main && this.#main) || this.#release);
  property = $derived.by(() => this.site.properties.find((p) => p.id === this.filters.property)!);
  unit = $derived.by(() => this.property.laws.find((l) => l.id === this.filters.law)?.unit ?? '');

  shown = $derived.by(() =>
    this.entries
      .filter((e) => matches(e, this.filters))
      .sort((a, b) => a.material.localeCompare(b.material) || a.source.year - b.source.year)
  );
  current = $derived.by(() => this.shown.find((e) => e.id === this.filters.record));
  mean = $derived.by(() => (this.filters.mean ? mean(this.shown) : null));

  /** the colour of each record shown, and what the colours mean */
  colouring = $derived.by((): { colours: Map<string, string>; legend: Group[] } => {
    const by = this.filters.colour;
    if (by === 'material') {
      const slots = this.materialSlots;
      const colour = (e: Entry) => `var(--series-${slots.get(e.record.material) ?? 0})`;
      return { colours: new Map(this.shown.map((e) => [e.id, colour(e)])), legend: [] };
    }
    const { colours, legend, slots } = groups(this.shown, by, this.#slots.get(by));
    if (slots) this.#slots.set(by, slots);
    return { colours, legend };
  });
  materialSlots = $derived.by(() => {
    const slots = assignSlots(this.filters.materials, this.#slots.get('material'));
    this.#slots.set('material', slots);
    return slots;
  });
  /** the colour of a material chosen, when colour means the material */
  materialColour(id: string): string | null {
    return this.filters.colour === 'material' ? `var(--series-${this.materialSlots.get(id) ?? 0})` : null;
  }

  properties = $derived.by(() =>
    this.site.properties.map((p) => ({ ...p, n: this.entries.filter((e) => e.record.property === p.id).length }))
  );
  menus = $derived.by(() => {
    const n = tally(this.entries.filter((e) => matches(e, this.filters, 'materials')).map((e) => e.record.material));
    return this.site.material_groups.map((group) => {
      const members = Object.entries(this.site.materials)
        .filter(([, m]) => m.group === group)
        .map(([id, m]) => ({ id, name: m.name, n: n.get(id) ?? 0 }))
        .sort((a, b) => b.n - a.n || a.name.localeCompare(b.name));
      return { group, members, chosen: members.filter((m) => this.filters.materials.includes(m.id)).length };
    });
  });
  statuses = $derived.by(() => {
    const n = tally(this.entries.filter((e) => matches(e, this.filters, 'statuses')).map((e) => e.status));
    const others = new Set(this.entries.map((e) => e.status).filter((s) => !STATUSES.includes(s)));
    return [...STATUSES, ...[...others].sort()].map((id) => ({
      id,
      n: n.get(id) ?? 0,
      on: this.filters.statuses === null || this.filters.statuses.includes(id)
    }));
  });
  /** publication years of the whole database */
  years = $derived.by(() => {
    const years = this.entries.map((e) => e.source.year);
    return { first: Math.min(...years), last: Math.max(...years) };
  });

  // ---- the address ----

  /** Takes the view an address describes; with an empty one, the choices of the last visit */
  open(search: string, hash: string) {
    const { properties } = this.site;
    if (search.length > 1 || hash.length > 1) {
      const filters = parse(search, hash, properties);
      const entry = this.#find(filters.record, filters.main);
      // a link to a record alone shows it among the records of its material
      if (entry && search.length <= 1) filters.materials = [entry.record.material];
      this.filters = entry ? reveal(filters, entry) : filters;
    } else {
      this.filters = parse(stored() ?? '?material=tungsten,316l_steel', '', properties);
    }
    // without a release, the site already shows the branch it is built from
    if (!this.site.dev) this.filters.main = false;
    if (this.filters.main) void this.#loadMain();
  }

  /** Without the record that was open when a filter hides it: the link would undo the filter */
  get address(): string {
    const hidden = !this.loading && !this.current && !this.missing;
    const filters = hidden ? { ...this.filters, record: null } : this.filters;
    return format(filters, this.site.properties);
  }

  /** Keeps the choices for the next visit. Not those that hide records or
   * change the database: coming back to them unaware would mislead. */
  store() {
    const { property, law, materials, inverse, colour } = this.filters;
    const kept = { ...everything(property, this.site.properties), law, materials, inverse, colour };
    try {
      localStorage.setItem(STORED, format(kept, this.site.properties));
    } catch {
      // private browsing
    }
  }

  // ---- choices ----

  chooseProperty(property: Property) {
    const { law } = everything(property, this.site.properties);
    Object.assign(this.filters, { property, law, record: null });
  }
  toggleMaterial(id: string) {
    const { materials } = this.filters;
    this.filters.materials = materials.includes(id) ? materials.filter((m) => m !== id) : [...materials, id];
  }
  toggleIsotope(isotope: Filters['isotopes'][number]) {
    const on = new Set(this.filters.isotopes);
    if (!on.delete(isotope)) on.add(isotope);
    if (on.size) this.filters.isotopes = (['H', 'D', 'T'] as const).filter((i) => on.has(i)); // one stays on
  }
  toggleStatus(status: string) {
    const all = this.statuses;
    const on = all.filter((s) => (s.id === status ? !s.on : s.on)).map((s) => s.id);
    if (on.length) this.filters.statuses = on.length === all.length ? null : on;
  }
  /** Shows every record of the property again */
  widen() {
    const { isotopes, statuses, years } = everything(this.filters.property, this.site.properties);
    Object.assign(this.filters, { isotopes, statuses, years, materials: [] });
  }
  select(id: string | null) {
    this.filters.record = this.filters.record === id ? null : id;
  }

  // ---- the latest release, or main ----

  async showMain(main: boolean) {
    this.filters.main = main;
    if (main) await this.#loadMain();
  }

  difference(id: string): Difference | null {
    const dev = this.site.dev;
    if (!dev) return null;
    if (dev.changed.includes(id)) return 'changed';
    if (this.filters.main) return dev.added.includes(id) ? 'added' : null;
    return dev.removed.includes(id) ? 'removed' : null;
  }

  /** The record of the address, when the database shown does not have it */
  missing = $derived.by(() => {
    const id = this.filters.record;
    if (!id || this.loading || this.entries.some((e) => e.id === id)) return null;
    return { id, onMain: !this.filters.main && !!this.site.dev?.added.includes(id) };
  });

  #find(id: string | null, main: boolean): Entry | undefined {
    const entries = main ? this.#main : this.#release;
    return id ? entries?.find((e) => e.id === id) : undefined;
  }

  async #loadMain() {
    this.mainError = false;
    if (!this.#main) {
      try {
        this.#main = toEntries(await loadMain(), this.site);
      } catch {
        this.mainError = true;
        this.filters.main = false;
        return;
      }
    }
    // a link to a record of main could not be followed before it was loaded
    const entry = this.filters.main && this.#find(this.filters.record, true);
    if (entry && !matches(entry, this.filters)) this.filters = reveal(this.filters, entry);
  }
}

function tally(values: string[]): Map<string, number> {
  const n = new Map<string, number>();
  for (const v of values) n.set(v, (n.get(v) ?? 0) + 1);
  return n;
}

function stored(): string | null {
  try {
    return localStorage.getItem(STORED);
  } catch {
    return null;
  }
}
