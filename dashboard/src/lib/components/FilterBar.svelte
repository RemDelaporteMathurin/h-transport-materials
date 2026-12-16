<script lang="ts">
  import { capital } from '#lib/format.ts';
  import { ISOTOPES } from '#lib/filters.ts';
  import type { Explorer } from '#lib/explorer.svelte.ts';
  import Menu from './Menu.svelte';

  let { explorer }: { explorer: Explorer } = $props();
  const filters = $derived(explorer.filters);
  const years = $derived(filters.years);
  const yearLabel = $derived.by(() => {
    const [from, to] = years;
    if (from === null && to === null) return 'Publication year';
    if (from === to) return `Published in ${from}`;
    if (to === null) return `Published from ${from}`;
    return from === null ? `Published to ${to}` : `Published ${from}–${to}`;
  });

  /** Read when the field is left or Enter is pressed: not at each digit */
  function setYear(end: 0 | 1, input: HTMLInputElement) {
    const value = input.value === '' || !input.checkValidity() ? null : Number(input.value);
    if (value === null) input.value = '';
    explorer.filters.years[end] = value;
  }
</script>

<div class="filters">
  <div class="tabs" role="group" aria-label="Property">
    {#each explorer.properties as p (p.id)}
      <button type="button" aria-pressed={p.id === filters.property} onclick={() => explorer.chooseProperty(p.id)}>
        {p.label} <span>{p.n}</span>
      </button>
    {/each}
  </div>
  <div class="row">
    {#if explorer.property.laws.length > 1}
      <div class="switch" role="group" aria-label="Law">
        {#each explorer.property.laws as l (l.id)}
          <button type="button" aria-pressed={l.id === filters.law} onclick={() => (explorer.filters.law = l.id)}>
            {l.label}
          </button>
        {/each}
      </div>
    {/if}
    <div class="switch" role="group" aria-label="Isotope">
      {#each ISOTOPES as i (i)}
        <button type="button" aria-pressed={filters.isotopes.includes(i)} onclick={() => explorer.toggleIsotope(i)}>{i}</button>
      {/each}
    </div>

    {#each explorer.menus as { group, members, chosen } (group)}
      <Menu label={group} count={chosen}>
        {#each members as m (m.id)}
          <label class="option" class:quiet={!m.n}>
            <input type="checkbox" checked={filters.materials.includes(m.id)} onchange={() => explorer.toggleMaterial(m.id)} />
            {m.name}<span>{m.n}</span>
          </label>
        {/each}
      </Menu>
    {/each}

    <span class="rule"></span>

    <Menu label="Status" count={filters.statuses?.length}>
      {#each explorer.statuses as s (s.id)}
        <label class="option" class:quiet={!s.n}>
          <input
            type="checkbox"
            checked={s.on}
            onchange={(event) => {
              explorer.toggleStatus(s.id);
              // the last status stays on
              event.currentTarget.checked = filters.statuses?.includes(s.id) ?? true;
            }}
          />
          {capital(s.id)}<span>{s.n}</span>
        </label>
      {/each}
    </Menu>
    <Menu label={yearLabel} active={years[0] !== null || years[1] !== null}>
      <div class="years">
        <label>
          From
          <input
            type="number"
            min="1000"
            max="9999"
            value={years[0]}
            placeholder={String(explorer.years.first)}
            onchange={(event) => setYear(0, event.currentTarget)}
          />
        </label>
        <label>
          to
          <input
            type="number"
            min="1000"
            max="9999"
            value={years[1]}
            placeholder={String(explorer.years.last)}
            onchange={(event) => setYear(1, event.currentTarget)}
          />
        </label>
        {#if years[0] !== null && years[1] !== null && years[0] > years[1]}
          <p role="alert">The first year is after the last one.</p>
        {/if}
        {#if years[0] !== null || years[1] !== null}
          <button class="link" type="button" onclick={() => (explorer.filters.years = [null, null])}>Any year</button>
        {/if}
      </div>
    </Menu>
  </div>
</div>

<style>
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
  .row {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    padding: 12px 0;
  }
  .rule {
    width: 1px;
    margin: 4px;
    background: var(--rule);
  }
  @media (max-width: 700px) {
    .rule {
      display: none;
    }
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
  .years p {
    color: var(--caution);
  }
</style>
