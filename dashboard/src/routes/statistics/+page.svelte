<script lang="ts">
  import { untrack } from 'svelte';
  import { afterNavigate, goto } from '$app/navigation';
  import { resolve } from '$app/paths';
  import { entries as toEntries, type Entry } from '#lib/data/entries.ts';
  import { loadDatabase, loadMain, loadSite } from '#lib/data/load.ts';
  import type { SiteData } from '#lib/data/types.ts';
  import { ISOTOPES } from '#lib/filters.ts';
  import {
    counted,
    explorerAddress,
    formatStatistics,
    materialMenus,
    nothingChosen,
    parseStatistics,
    SPLITS,
    statistics,
    type StatisticsFilters
  } from '#lib/statistics.ts';
  import BarChart from '#lib/components/BarChart.svelte';
  import CoverageMap from '#lib/components/CoverageMap.svelte';
  import X from '@lucide/svelte/icons/x';
  import HelpLink from '#lib/components/HelpLink.svelte';
  import MaterialMenu from '#lib/components/MaterialMenu.svelte';
  import Panel from '#lib/components/Panel.svelte';
  import type { PageProps } from './$types';

  let { data }: PageProps = $props();

  let site = $state.raw<SiteData | null>(null);
  let release = $state.raw<Entry[] | null>(null);
  let main = $state.raw<Entry[] | null>(null);
  let filters = $state<StatisticsFilters>(nothingChosen());
  let error = $state('');
  let mainError = $state(false);
  /** the address this page wrote last: any other one comes from the reader */
  let written: string | null = null;

  // while main loads, the release stays, dimmed: the page does not empty and fill again
  const entries = $derived((filters.main && main) || release);
  const loadingMain = $derived(filters.main && !main);
  const stats = $derived(site && entries ? statistics(entries, filters, site) : data.whole);
  const menus = $derived(site && entries ? materialMenus(entries, filters, site) : []);
  const explorer = $derived(site && entries ? explorerAddress(entries, filters, site.properties) : null);
  const span = $derived.by(() => {
    const years = (entries ?? []).map((e) => e.source.year);
    return years.length ? { first: Math.min(...years), last: Math.max(...years) } : null;
  });
  const yearLabel = $derived.by(() => {
    const [from, to] = filters.years;
    if (from === null && to === null) return 'Publication year';
    if (from === to) return `Published in ${from}`;
    if (to === null) return `Published from ${from}`;
    return from === null ? `Published to ${to}` : `Published ${from}–${to}`;
  });
  const chosen = $derived(filters.property !== null || filters.materials.length > 0 || filters.isotopes.length < 3 || filters.years.some((y) => y !== null));

  async function showMain(on: boolean) {
    filters.main = on;
    if (!on || main || !site) return;
    mainError = false;
    try {
      main = toEntries(await loadMain(), site);
    } catch {
      mainError = true;
      filters.main = false;
    }
  }

  function open() {
    if (!site) return;
    filters = parseStatistics(location.search, site.properties);
    // without a release, the site already shows the branch it is built from
    if (!site.dev) filters.main = false;
    if (filters.main) void showMain(true);
  }

  afterNavigate(async () => {
    if (site) {
      if (location.search !== written) open();
      return;
    }
    try {
      const loaded = await loadSite();
      release = toEntries(await loadDatabase(), loaded);
      site = loaded;
      open();
    } catch (e) {
      error = e instanceof Error ? e.message : String(e);
    }
  });

  // the address follows the view, so that it can be copied at any time
  $effect(() => {
    if (!site) return;
    const address = formatStatistics(filters);
    untrack(() => {
      written = address;
      if (location.search !== address) void goto(address || location.pathname, { shallow: true, replace: true });
    });
  });

  function toggleMaterial(id: string) {
    const { materials } = filters;
    filters.materials = materials.includes(id) ? materials.filter((m) => m !== id) : [...materials, id];
  }
  function toggleIsotope(isotope: (typeof ISOTOPES)[number]) {
    const on = new Set(filters.isotopes);
    if (!on.delete(isotope)) on.add(isotope);
    if (on.size) filters.isotopes = ISOTOPES.filter((i) => on.has(i)); // one stays on
  }
  function setYear(end: 0 | 1, input: HTMLInputElement) {
    const value = input.value === '' || !input.checkValidity() ? null : Number(input.value);
    if (value === null) input.value = '';
    filters.years[end] = value;
  }
  const n = (property: string | null) => (entries ?? []).filter((e) => counted(e, { ...filters, property: null }) && (property === null || e.record.property === property)).length;
</script>

<svelte:head>
  <title>Statistics | H-Transport Materials</title>
  <meta name="description" content="What the H-Transport Materials database holds: records per property, material, isotope, publication year and journal." />
</svelte:head>

<div class="page">
  <h1>Statistics</h1>
  <p class="quiet">
    {#if !site}
      The whole database.
    {:else if loadingMain}
      <span aria-live="polite">Loading the main branch…</span>
    {:else if filters.main}
      The main branch, not released.
    {:else}
      {site.dev ? 'Database release' : 'Development build'} <b>{site.shown.version}</b>.
    {/if}
    <HelpLink to="statistics" about="what the statistics count" />
  </p>

  {#if error}
    <p class="notice" role="alert">The database could not be loaded ({error}): the numbers are those of the whole database. Reload the page to try again.</p>
  {/if}

  {#if site && entries}
    <div class="filters">
      <div class="tabs" role="group" aria-label="Property">
        <button type="button" aria-pressed={filters.property === null} onclick={() => (filters.property = null)}>
          All properties <span>{n(null)}</span>
        </button>
        {#each site.properties as p (p.id)}
          <button type="button" aria-pressed={filters.property === p.id} onclick={() => (filters.property = p.id)}>
            {p.label} <span>{n(p.id)}</span>
          </button>
        {/each}
      </div>
      <div class="row">
        <div class="switch" role="group" aria-label="Isotope">
          {#each ISOTOPES as i (i)}
            <button type="button" aria-pressed={filters.isotopes.includes(i)} onclick={() => toggleIsotope(i)}>{i}</button>
          {/each}
        </div>
        {#each menus as { group, members } (group)}
          <MaterialMenu {group} {members} selected={filters.materials} ontoggle={toggleMaterial} />
        {/each}
        <Panel label={yearLabel} active={filters.years.some((y) => y !== null)}>
          <div class="years">
            <label>
              From
              <input type="number" min="1000" max="9999" value={filters.years[0]} placeholder={String(span?.first ?? '')} onchange={(event) => setYear(0, event.currentTarget)} />
            </label>
            <label>
              to
              <input type="number" min="1000" max="9999" value={filters.years[1]} placeholder={String(span?.last ?? '')} onchange={(event) => setYear(1, event.currentTarget)} />
            </label>
            {#if filters.years[0] !== null && filters.years[1] !== null && filters.years[0] > filters.years[1]}
              <p class="caution" role="alert">The first year is after the last one.</p>
            {/if}
            {#if filters.years.some((y) => y !== null)}
              <button class="link" type="button" onclick={() => (filters.years = [null, null])}>Any year</button>
            {/if}
          </div>
        </Panel>
        {#if site.dev}
          <div class="switch" role="group" aria-label="Database">
            <button type="button" aria-pressed={!filters.main} onclick={() => showMain(false)}>Release {site.shown.version}</button>
            <button type="button" aria-pressed={filters.main} onclick={() => showMain(true)}>Main</button>
          </div>
        {/if}
      </div>
      {#if chosen}
        <div class="chosen">
          {#each filters.materials as id (id)}
            {@const name = site.materials[id]?.name ?? id}
            <button class="chip" type="button" onclick={() => toggleMaterial(id)} aria-label="Remove {name}">{name} <X class="quiet" size={14} /></button>
          {/each}
          {#if chosen}
            <button class="link" type="button" onclick={() => (filters = { ...nothingChosen(), main: filters.main, decades: filters.decades, split: filters.split })}>Count everything</button>
          {/if}
          {#if explorer}<a href="{resolve('/')}{explorer}">Show these records in the explorer</a>{/if}
        </div>
      {/if}
    </div>
  {:else if !error}
    <p class="quiet" aria-live="polite">Loading the database…</p>
  {/if}
  {#if mainError}<p class="notice" role="alert">The main branch could not be loaded. Try again later.</p>{/if}

  <div class="numbers" class:stale={loadingMain}>
  <dl class="cards">
    <div><dt>Records</dt><dd>{stats.totals.records}</dd></div>
    <div><dt>Materials</dt><dd>{stats.totals.materials}</dd></div>
    <div><dt>Papers</dt><dd>{stats.totals.papers}</dd></div>
    <div><dt>Records with data points</dt><dd>{stats.totals.points}</dd></div>
  </dl>

  <div class="small">
    <section>
      <h2>Records per property</h2>
      <BarChart bars={stats.property} axis="Property" horizontal />
    </section>
    <section>
      <h2>Records per kind of material</h2>
      <BarChart bars={stats.group} axis="Kind of material" horizontal />
    </section>
    <section>
      <h2>Records per isotope</h2>
      <BarChart bars={stats.isotope} axis="Isotope" />
    </section>
  </div>

  {#if site}
    <div class="tools">
      <label>
        Split the papers by
        <select bind:value={filters.split}>
          {#each SPLITS as s (s.id)}<option value={s.id}>{s.label}</option>{/each}
        </select>
      </label>
      {#if filters.split === 'material' && !filters.materials.length}
        <span class="quiet">the eight materials with most records; choose materials above to compare others</span>
      {/if}
    </div>
  {/if}

  <section>
    <div class="heading">
      <h2>Papers per publication {filters.decades ? 'decade' : 'year'}</h2>
      {#if site}
        <div class="switch" role="group" aria-label="Time step">
          <button type="button" aria-pressed={!filters.decades} onclick={() => (filters.decades = false)}>Year</button>
          <button type="button" aria-pressed={filters.decades} onclick={() => (filters.decades = true)}>Decade</button>
        </div>
      {/if}
    </div>
    <BarChart bars={stats.years} axis="Publication {filters.decades ? 'decade' : 'year'}" />
  </section>

  <section>
    <h2>Papers per journal</h2>
    <BarChart bars={stats.venues} axis="Journal or kind of source" horizontal />
  </section>

  <section>
    <div class="heading">
      <h2 id="coverage">Records per material and property</h2>
      {#if site}
        <div class="switch" role="group" aria-label="Columns">
          <button type="button" aria-pressed={!filters.coverIsotopes} onclick={() => (filters.coverIsotopes = false)}>Per property</button>
          <button type="button" aria-pressed={filters.coverIsotopes} onclick={() => (filters.coverIsotopes = true)}>Per property and isotope</button>
        </div>
      {/if}
    </div>
    <CoverageMap coverage={stats.coverage} properties={site?.properties ?? data.properties} filters={site ? filters : null} />
  </section>

  <section>
    <h2>Size of the database per version</h2>
    <p class="quiet">The whole database of each version, whatever is chosen above.</p>
    <div class="small">
      {#each data.sizes as { title, bars } (title)}
        <section>
          <h3>{title}</h3>
          <BarChart {bars} axis="Version" />
        </section>
      {/each}
    </div>
  </section>
  </div>
</div>

<style>
  .page {
    padding: 20px var(--gutter) 0;
  }
  h1 {
    font-size: 28px;
    font-weight: 650;
    line-height: 1.2;
  }
  h2 {
    font-size: 18px;
    font-weight: 600;
  }
  section {
    min-width: 0;
    margin-top: 32px;
  }
  section section {
    margin-top: 12px;
  }
  h3 {
    color: var(--ink-2);
    font-size: 16px;
    font-weight: 600;
  }
  .notice {
    margin: 12px 0;
    padding: 8px 12px;
    border-radius: 4px;
    background: var(--caution-wash);
  }
  .tabs {
    display: flex;
    gap: 24px;
    overflow-x: auto;
    margin-top: 12px;
    border-bottom: 1px solid var(--rule);
  }
  .tabs button {
    padding: 12px 0 8px;
    border: 0;
    border-bottom: 2px solid transparent;
    background: none;
    color: var(--ink-2);
    font-size: 17px;
    white-space: nowrap;
  }
  .tabs button:focus-visible {
    outline-offset: -2px;
  }
  .tabs button[aria-pressed='true'] {
    border-color: var(--accent);
    color: var(--ink);
    font-weight: 600;
  }
  .tabs span {
    color: var(--ink-2);
    font-size: 14px;
    font-weight: 400;
  }
  .row,
  .chosen,
  .tools,
  .heading {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px 12px;
  }
  .row {
    padding: 12px 0 4px;
  }
  .chosen {
    padding: 4px 0;
    font-size: 15px;
  }
  .chip {
    min-height: 28px;
    padding: 0 4px;
    border: 0;
    background: none;
  }
  .years {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px;
    width: 270px;
    padding: 6px 14px;
  }
  .years input {
    width: 76px;
    margin-left: 4px;
    padding: 4px 6px;
    border: 1px solid var(--rule);
    border-radius: 4px;
    background: var(--page);
  }
  .numbers {
    transition: opacity 0.2s;
  }
  .stale {
    opacity: 0.55;
  }
  .caution {
    color: var(--caution);
  }
  .cards {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(170px, 1fr));
    gap: 12px;
    margin: 20px 0 0;
  }
  .cards div {
    padding: 12px 16px;
    border: 1px solid var(--rule);
    border-radius: 4px;
    background: var(--raised);
  }
  .cards dt {
    color: var(--ink-2);
    font-size: 15px;
  }
  .cards dd {
    margin: 0;
    font-size: 30px;
    font-weight: 650;
  }
  .small {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
    gap: 0 28px;
  }
  .tools {
    margin-top: 36px;
    padding: 10px 0;
    border-top: 1px solid var(--rule);
    font-size: 15px;
  }
  .tools select {
    min-height: 34px;
    margin-left: 4px;
    padding: 4px 8px;
    border: 1px solid var(--rule);
    border-radius: 4px;
    background: var(--page);
  }
  .heading {
    justify-content: space-between;
  }
</style>
