<script lang="ts">
  import { onMount, untrack } from 'svelte';
  import { afterNavigate, goto } from '$app/navigation';
  import { resolve } from '$app/paths';
  import Plus from '@lucide/svelte/icons/plus';
  import X from '@lucide/svelte/icons/x';
  import { COLOURINGS, DASHES } from '#lib/colours.ts';
  import { newRecord } from '#lib/contribute.ts';
  import { loadSite } from '#lib/data/load.ts';
  import { Explorer } from '#lib/explorer.svelte.ts';
  import { ISOTOPES } from '#lib/filters.ts';
  import { energy, number } from '#lib/format.ts';
  import { keep, keepFitted, restore, restoreFitted, type Dataset } from '#lib/overlay.ts';
  import HelpLink from '#lib/components/HelpLink.svelte';
  import ExportMenu from '#lib/components/ExportMenu.svelte';
  import FilterBar from '#lib/components/FilterBar.svelte';
  import OwnData from '#lib/components/OwnData.svelte';
  import Plot from '#lib/components/Plot.svelte';
  import RecordDrawer from '#lib/components/RecordDrawer.svelte';
  import RecordTable from '#lib/components/RecordTable.svelte';
  import VersionBar from '#lib/components/VersionBar.svelte';

  const DASH_ARRAYS = { solid: '', dash: '8 5', dot: '2 3' };

  let explorer = $state.raw<Explorer | null>(null);
  let error = $state('');
  let hovered = $state<string | null>(null);
  /** the reader's own points, kept for the tab of the browser */
  let own = $state<Dataset[]>([]);
  let ownFit = $state(false);
  let ownRestored = $state(false);
  onMount(() => {
    own = restore();
    ownFit = restoreFitted();
    ownRestored = true;
  });
  $effect(() => {
    if (!ownRestored) return;
    keep(own);
    keepFitted(ownFit);
  });
  /** the address this page wrote last: any other one comes from the reader */
  let written: string | null = null;

  const here = () => location.search + location.hash;

  function read() {
    if (explorer && here() !== written) explorer.open(location.search, location.hash);
  }

  // on arrival, and when a link or the history leads to another view of this page
  afterNavigate(async () => {
    if (explorer) return read();
    try {
      const loaded = await Explorer.load(await loadSite());
      loaded.open(location.search, location.hash);
      explorer = loaded;
    } catch (e) {
      error = e instanceof Error ? e.message : String(e);
    }
  });

  // the address follows the view, so that it can be copied at any time
  $effect(() => {
    if (!explorer) return;
    const address = explorer.address;
    explorer.store();
    untrack(() => {
      written = address;
      if (here() !== address) void goto(address, { shallow: true, replace: true });
    });
  });


  function tag(id: string): string | null {
    const kind = explorer?.difference(id);
    if (!kind || !explorer) return null;
    if (kind === 'added') return 'not released';
    if (kind === 'removed') return 'removed on main';
    return explorer.filters.main ? `changed since ${explorer.site.shown.version}` : 'changed on main';
  }
</script>

<svelte:head>
  <title>H-Transport Materials</title>
  <meta
    name="description"
    content="Hydrogen isotope transport properties from the published literature, each traced to its source."
  />
</svelte:head>

<svelte:window onhashchange={read} onkeydown={(event) => event.key === 'Escape' && !event.defaultPrevented && explorer?.select(null)} />

<h1 class="hidden">Explorer</h1>

{#if error}
  <p class="message" role="alert">The database could not be loaded ({error}). Reload the page to try again.</p>
{:else if !explorer}
  <p class="message quiet">Loading the database…</p>
{:else}
  {@const { filters, shown, current, site, property, unit, colouring } = explorer}
  {@const focused = shown.find((e) => e.id === (hovered ?? current?.id))}
  <VersionBar {explorer} />
  <FilterBar {explorer} />

  {#if explorer.missing}
    <p class="notice" role="status">
      {#if explorer.missing.onMain}
        <code>{explorer.missing.id}</code> is on the main branch and not released yet.
        <button class="link" type="button" onclick={() => explorer?.showMain(true)}>Show main</button>
      {:else}
        There is no record <code>{explorer.missing.id}</code> in this database.
      {/if}
    </p>
  {/if}

  <div class="layout" class:open={current}>
    <div class="work">
      <div class="above">
        <div class="legend">
          {#each filters.materials as id (id)}
            {@const name = site.materials[id]?.name ?? id}
            {@const colour = explorer.materialColour(id)}
            <button class="chip" type="button" onclick={() => explorer?.toggleMaterial(id)} aria-label="Remove {name}">
              {#if colour}<span class="line" style:background={colour}></span>{/if}
              {name} <X class="quiet" size={14} />
            </button>
          {:else}
            <span class="quiet">All materials{filters.colour === 'material' ? '. Choose some above to give each a colour.' : ''}</span>
          {/each}
          {#if filters.materials.length > 1}
            <button class="link" type="button" onclick={() => (filters.materials = [])}>Clear all</button>
          {/if}
        </div>
        <div class="tools">
          <label>
            Colour by
            <select bind:value={filters.colour}>
              {#each COLOURINGS as c (c.id)}<option value={c.id}>{c.label}</option>{/each}
            </select>
          </label>
          <label><input type="checkbox" bind:checked={filters.points} /> Data points</label>
          <label><input type="checkbox" bind:checked={filters.mean} /> Mean</label>
          <label><input type="checkbox" bind:checked={filters.spread} /> Spread</label>
          <div class="switch" role="group" aria-label="Horizontal axis">
            <button type="button" aria-pressed={filters.inverse} onclick={() => (filters.inverse = true)}>1000/T</button>
            <button type="button" aria-pressed={!filters.inverse} onclick={() => (filters.inverse = false)}>T</button>
          </div>
        </div>
      </div>

      {#if colouring.legend.length}
        <ul class="colours" aria-label="Colours">
          {#each colouring.legend as g (g.label)}
            <li><span class="line" style:background={g.colour}></span> {g.label} <span class="quiet">{g.n}</span></li>
          {/each}
        </ul>
      {/if}

      <Plot
        entries={shown}
        {property}
        {unit}
        colours={colouring.colours}
        mean={explorer.mean}
        spread={explorer.spread}
        inverse={filters.inverse}
        showPoints={filters.points}
        focus={hovered ?? current?.id ?? null}
        onselect={(id) => explorer?.select(id)}
        own={own.filter((d) => d.property === property.id && d.law === filters.law)}
        {ownFit}
      />

      <OwnData
        datasets={own}
        {property}
        law={property.laws.find((l) => l.id === filters.law) ?? property.laws[0]!}
        {unit}
        {shown}
        fitted={ownFit}
        onfit={(v) => (ownFit = v)}
        onadd={(d) => (own = [...own, d])}
        onremove={(id) => (own = own.filter((d) => d.id !== id))}
      />

      <p class="key">
        {#each ISOTOPES.filter((i) => shown.some((e) => e.record.isotope === i)) as i (i)}
          <span>
            <svg width="30" height="4" aria-hidden="true">
              <line
                x2="30"
                y1="2"
                y2="2"
                stroke="currentColor"
                stroke-width="2"
                stroke-dasharray={DASH_ARRAYS[DASHES[i]]}
              />
            </svg>
            {i}
          </span>
        {/each}
        {#if filters.points && shown.some((e) => e.points)}<span>○ measured</span>{/if}
        {#if explorer.mean}
          <span>
            <svg width="30" height="4" aria-hidden="true">
              <line x2="30" y1="2" y2="2" stroke="currentColor" stroke-width="3" stroke-dasharray="9 3 3 3" />
            </svg>
            mean law of {explorer.mean.n} records, over all their temperatures: {number(explorer.mean.preExp)} {unit}, {energy(explorer.mean.energy)} eV
            <HelpLink to="mean" about="what the mean shows" />
          </span>
        {/if}
        {#if filters.spread}
          <span>
            {#if explorer.spread.length}
              <svg width="30" height="12" aria-hidden="true">
                <rect x="0.5" y="0.5" width="29" height="11" fill="currentColor" fill-opacity="0.12" stroke="currentColor" />
              </svg>
              spread of the records that cover each temperature (one geometric standard deviation)
            {:else}
              no spread: fewer than three records cover the same temperature
            {/if}
            <HelpLink to="spread" about="what the spread shows" />
          </span>
        {/if}
        {#if focused?.band}
          <span>
            shaded: {focused.band.from === 'fit' ? "95% band of HTM's fit" : 'uncertainty given by the paper'}, {focused.label}
            <HelpLink to="uncertainty" about="error bars and bands" />
          </span>
        {/if}
        <span>Each curve covers the temperature range of its source.</span>
      </p>

      <div class="heading">
        <h2>{shown.length} {shown.length === 1 ? 'record' : 'records'}</h2>
        <span class="add">
          <ExportMenu
            {shown}
            property={property.id}
            main={filters.main}
            version={site.shown.version}
            hasPage={(e) => explorer?.difference(e.id) !== 'added'}
          />
          <a href="{resolve('/contribute')}{newRecord(filters)}"><Plus />Add a missing paper</a>
        </span>
      </div>
      {#if shown.length}
        <RecordTable
          entries={shown}
          {unit}
          colours={colouring.colours}
          {tag}
          selected={current?.id ?? null}
          onselect={(id) => explorer?.select(id)}
          onhover={(id) => (hovered = id)}
        />
      {:else}
        <p class="quiet">
          No {property.label.toLowerCase()} record for these choices.
          <button class="link" type="button" onclick={() => explorer?.widen()}>
            Show every {property.label.toLowerCase()} record
          </button>
        </p>
      {/if}
    </div>
    {#if current}
      <div class="drawer">
        <RecordDrawer
          entry={current}
          {property}
          difference={explorer.difference(current.id)}
          main={filters.main}
          release={site.shown.version}
          repository={site.repository}
          ref={filters.main && site.dev ? site.dev.ref : site.shown.ref}
          onswitch={(main) => explorer?.showMain(main)}
          onclose={() => explorer?.select(null)}
        />
      </div>
    {/if}
  </div>
{/if}

<style>
  .message {
    min-height: 60vh;
    padding: 32px var(--gutter);
  }
  .notice {
    margin: 0 var(--gutter) 12px;
    padding: 8px 12px;
    border-radius: 4px;
    background: var(--caution-wash);
  }
  .layout {
    padding: 4px var(--gutter) 0;
  }
  .work {
    min-width: 0;
  }
  .above,
  .legend,
  .tools {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px 12px;
    font-size: 15px;
  }
  .above {
    justify-content: space-between;
  }
  .chip {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    min-height: 28px;
    padding: 0 4px;
    border: 0;
    background: none;
  }
  .line {
    width: 20px;
    height: 3px;
  }
  .colours {
    display: flex;
    flex-wrap: wrap;
    gap: 4px 20px;
    margin: 6px 0 0;
    padding: 0;
    list-style: none;
    font-size: 15px;
  }
  .colours .line {
    display: inline-block;
    margin-right: 4px;
    vertical-align: 4px;
  }
  .tools select {
    min-height: 34px;
    margin-left: 4px;
    padding: 4px 8px;
    border: 1px solid var(--rule);
    border-radius: 4px;
    background: var(--page);
  }
  .add {
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    gap: 0 20px;
    margin-left: auto;
    font-size: 15px;
  }
  .key {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 4px 20px;
    color: var(--ink-2);
    font-size: 14px;
  }
  .key svg {
    vertical-align: 3px;
  }
  .heading {
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    gap: 0 14px;
    margin: 28px 0 8px;
  }
  h2 {
    font-size: 18px;
    font-weight: 600;
  }
  .drawer {
    background: var(--page);
  }
  @media (min-width: 1100px) {
    .layout.open {
      display: grid;
      grid-template-columns: minmax(0, 1fr) 380px;
      gap: 28px;
    }
    .drawer {
      position: sticky;
      top: 0;
      align-self: start;
      max-height: 100vh;
      overflow-y: auto;
      padding: 4px 4px 24px 24px;
      border-left: 1px solid var(--rule);
    }
  }
  @media (max-width: 1099px) {
    .drawer {
      position: fixed;
      z-index: 30;
      inset: 0 0 0 auto;
      width: min(420px, 100vw);
      overflow-y: auto;
      padding: 16px 20px 32px;
      border-left: 1px solid var(--rule);
      box-shadow: -8px 0 24px rgb(0 0 0 / 0.14);
    }
  }
</style>
