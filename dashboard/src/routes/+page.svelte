<script lang="ts">
  // A first version of the layout, with real data: the choices live in the page
  // only. Status, release or main, the mean and the address come with the port.
  import { onMount } from 'svelte';
  import { SvelteSet } from 'svelte/reactivity';
  import { assignSlots, DASHES } from '#lib/colours.ts';
  import { entries as toEntries, type Entry } from '#lib/data/entries.ts';
  import { loadDatabase, loadSite } from '#lib/data/load.ts';
  import type { Isotope, Law, Property, SiteData } from '#lib/data/types.ts';
  import Menu from '#lib/components/Menu.svelte';
  import Plot from '#lib/components/Plot.svelte';
  import RecordDrawer from '#lib/components/RecordDrawer.svelte';
  import RecordTable from '#lib/components/RecordTable.svelte';

  const ISOTOPES: Isotope[] = ['H', 'D', 'T'];
  const DASH_ARRAYS = { solid: '', dash: '8 5', dot: '2 3' };

  let site = $state.raw<SiteData | null>(null);
  let all = $state.raw<Entry[]>([]);
  let error = $state('');

  let property = $state<Property>('diffusivity');
  let law = $state<Law>(null);
  const isotopes = new SvelteSet<Isotope>(ISOTOPES);
  const materials = new SvelteSet<string>(['tungsten', '316l_steel']);
  let inverse = $state(true);
  let showPoints = $state(true);
  let selected = $state<string | null>(null);
  let hovered = $state<string | null>(null);

  onMount(async () => {
    try {
      const [data, db] = await Promise.all([loadSite(), loadDatabase()]);
      all = toEntries(db, data);
      site = data;
    } catch (e) {
      error = e instanceof Error ? e.message : String(e);
    }
  });

  const info = $derived(site?.properties.find((p) => p.id === property));
  const unit = $derived(info?.laws.find((l) => l.id === law)?.unit ?? '');
  /** records of the property, law and isotopes chosen, whatever the material */
  const candidates = $derived(
    all.filter(
      ({ record: r }) => r.property === property && (r.law ?? null) === law && isotopes.has(r.isotope)
    )
  );
  const counts = $derived.by(() => {
    const n = new Map<string, number>();
    for (const { record } of candidates) n.set(record.material, (n.get(record.material) ?? 0) + 1);
    return n;
  });
  const shown = $derived(
    candidates
      .filter((e) => materials.size === 0 || materials.has(e.record.material))
      .sort((a, b) => a.material.localeCompare(b.material) || a.source.year - b.source.year)
  );
  const current = $derived(shown.find((e) => e.id === selected));

  let previous = new Map<string, number>();
  const slots = $derived((previous = assignSlots([...materials], previous)));

  const menus = $derived(
    site?.material_groups.map((group) => {
      const members = Object.entries(site!.materials)
        .filter(([, m]) => m.group === group)
        .map(([id, m]) => ({ id, name: m.name, n: counts.get(id) ?? 0 }))
        .sort((a, b) => b.n - a.n || a.name.localeCompare(b.name));
      return { group, members, chosen: members.filter((m) => materials.has(m.id)).length };
    }) ?? []
  );

  function chooseProperty(id: Property) {
    property = id;
    law = site?.properties.find((p) => p.id === id)?.laws[0]?.id ?? null;
  }
  function toggleMaterial(id: string) {
    if (!materials.delete(id)) materials.add(id);
  }
  function toggleIsotope(i: Isotope) {
    if (!isotopes.has(i)) isotopes.add(i);
    else if (isotopes.size > 1) isotopes.delete(i); // at least one stays on
  }
  function select(id: string) {
    selected = selected === id ? null : id;
  }
</script>

<svelte:head>
  <title>H-Transport Materials</title>
  <meta
    name="description"
    content="Hydrogen isotope transport properties from the published literature, each traced to its source."
  />
</svelte:head>

<svelte:window onkeydown={(event) => event.key === 'Escape' && (selected = null)} />

<h1 class="hidden">Explorer</h1>

{#if error}
  <p class="message" role="alert">The database could not be loaded ({error}). Reload the page to try again.</p>
{:else if !site || !info}
  <p class="message quiet">Loading the database…</p>
{:else}
  <div class="filters">
    <div class="tabs" role="group" aria-label="Property">
      {#each site.properties as p (p.id)}
        <button type="button" aria-pressed={p.id === property} onclick={() => chooseProperty(p.id)}>{p.label}</button>
      {/each}
    </div>
    <div class="row">
      {#if info.laws.length > 1}
        <div class="switch" role="group" aria-label="Law">
          {#each info.laws as l (l.id)}
            <button type="button" aria-pressed={l.id === law} onclick={() => (law = l.id)}>{l.label}</button>
          {/each}
        </div>
      {/if}
      <div class="switch" role="group" aria-label="Isotope">
        {#each ISOTOPES as i (i)}
          <button type="button" aria-pressed={isotopes.has(i)} onclick={() => toggleIsotope(i)}>{i}</button>
        {/each}
      </div>
      {#each menus as { group, members, chosen } (group)}
        <Menu label={group} {chosen}>
          {#each members as m (m.id)}
            <label class="option" class:quiet={!m.n}>
              <input type="checkbox" checked={materials.has(m.id)} onchange={() => toggleMaterial(m.id)} />
              {m.name}<span>{m.n}</span>
            </label>
          {/each}
        </Menu>
      {/each}
    </div>
  </div>

  <div class="layout" class:open={current}>
    <div class="work">
      <div class="above">
        <div class="legend">
          {#each [...materials] as id (id)}
            {@const name = site.materials[id]?.name}
            <button class="chip" type="button" onclick={() => materials.delete(id)} aria-label="Remove {name}">
              <span class="line" style:background="var(--series-{slots.get(id) ?? 0})"></span>
              {name} <span class="quiet">×</span>
            </button>
          {:else}
            <span class="quiet">All materials. Choose some above to give each a colour.</span>
          {/each}
          {#if materials.size > 1}
            <button class="link" type="button" onclick={() => materials.clear()}>Clear all</button>
          {/if}
        </div>
        <div class="tools">
          <label><input type="checkbox" bind:checked={showPoints} /> Data points</label>
          <div class="switch" role="group" aria-label="Horizontal axis">
            <button type="button" aria-pressed={inverse} onclick={() => (inverse = true)}>1000/T</button>
            <button type="button" aria-pressed={!inverse} onclick={() => (inverse = false)}>T</button>
          </div>
        </div>
      </div>

      <Plot
        entries={shown}
        property={info}
        {unit}
        {slots}
        {inverse}
        {showPoints}
        focus={hovered ?? current?.id ?? null}
        onselect={select}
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
        {#if showPoints && shown.some((e) => e.points)}<span>○ measured</span>{/if}
        <span>Each curve covers the temperature range of its source.</span>
      </p>

      <h2>{shown.length} {shown.length === 1 ? 'record' : 'records'}</h2>
      {#if shown.length}
        <RecordTable
          entries={shown}
          {unit}
          {slots}
          selected={current?.id ?? null}
          onselect={select}
          onhover={(id) => (hovered = id)}
        />
      {:else}
        <p class="quiet">
          No {info.label.toLowerCase()} for these choices.
          <button class="link" type="button" onclick={() => materials.clear()}>Show every material</button>
        </p>
      {/if}
    </div>
    {#if current}
      <div class="drawer"><RecordDrawer entry={current} property={info} onclose={() => (selected = null)} /></div>
    {/if}
  </div>
{/if}

<style>
  .message {
    min-height: 60vh;
    padding: 32px var(--gutter);
  }
  .filters {
    padding: 0 var(--gutter);
  }
  .tabs {
    display: flex;
    gap: 24px;
    overflow-x: auto;
    border-bottom: 1px solid var(--rule);
  }
  .tabs button {
    padding: 14px 0 10px;
    border: 0;
    border-bottom: 2px solid transparent;
    background: none;
    color: var(--ink-2);
    font-size: 17px;
  }
  .tabs button:focus-visible {
    outline-offset: -2px;
  }
  .tabs button[aria-pressed='true'] {
    border-color: var(--accent);
    color: var(--ink);
    font-weight: 600;
  }
  .row {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    padding: 12px 0;
  }
  .option {
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 5px 14px;
    cursor: pointer;
  }
  .option:hover {
    background: var(--sunken);
  }
  .option span {
    margin-left: auto;
    padding-left: 24px;
    color: var(--ink-2);
    font-variant-numeric: tabular-nums;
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
  h2 {
    margin: 28px 0 8px;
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
