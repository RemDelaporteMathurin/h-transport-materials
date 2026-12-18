<script lang="ts">
  // Records per material and property: an HTML table, read without a script,
  // each count shaded on one sequential scale and linked to the explorer.
  import { onMount } from 'svelte';
  import { resolve } from '$app/paths';
  import type { PropertyInfo } from '#lib/data/types.ts';
  import { wizardAddress } from '#lib/wizard.ts';
  import { cellAddress, COVERAGE_STEPS, coverageStep, type Coverage, type StatisticsFilters } from '#lib/statistics.ts';

  interface Props {
    coverage: Coverage;
    properties: PropertyInfo[];
    /** null before the database is loaded: the cells are not links then */
    filters: StatisticsFilters | null;
  }
  let { coverage, properties, filters }: Props = $props();

  const info = $derived(new Map(properties.map((p) => [p.id, p])));
  const byIsotope = $derived(coverage.columns.some((c) => c.isotope !== null));
  /** the kind of material shown, or null for all: one kind keeps the table short */
  let chosen = $state<string | null | undefined>(undefined);
  // the first kind until one is chosen, and again when the one chosen has no record left
  const kind = $derived(
    chosen === null ? null : coverage.groups.some((g) => g.group === chosen) ? chosen! : (coverage.groups[0]?.group ?? null)
  );
  // without a script, there is no menu: every kind is shown
  let menu = $state(false);
  onMount(() => (menu = true));
  const groups = $derived(!menu || kind === null ? coverage.groups : coverage.groups.filter((g) => g.group === kind));
  const gaps = $derived(groups.reduce((n, g) => n + g.rows.reduce((m, r) => m + r.cells.filter((c) => !c.records).length, 0), 0));
  const legend = COVERAGE_STEPS.map((low, k) => {
    const high = COVERAGE_STEPS[k + 1];
    return { step: k + 1, label: high === undefined ? `${low} or more` : high - 1 === low ? String(low) : `${low}–${high - 1}` };
  });
</script>

<p class="quiet">
  Where the database has data, and where it has none: {gaps} empty {gaps === 1 ? 'cell' : 'cells'} among the materials shown.
  Every choice above applies but the property. A number opens its records in the explorer.
</p>

{#if menu}
<div class="tools">
  <label>
    Kind of material
    <select value={kind ?? ''} onchange={(e) => (chosen = e.currentTarget.value || null)}>
      {#each coverage.groups as { group, rows } (group)}
        <option value={group}>{group} ({rows.length})</option>
      {/each}
      <option value="">All kinds ({coverage.groups.reduce((n, g) => n + g.rows.length, 0)})</option>
    </select>
  </label>
</div>
{/if}

<div class="legend" aria-hidden="true">
  Records:
  {#each legend as { step, label } (step)}
    <span class="key"><span class="swatch s{step}"></span>{label}</span>
  {/each}
  <span class="key"><span class="swatch s0"></span>none</span>
</div>

<div class="scroll">
  <table>
    <thead>
      <tr>
        <th scope="col" rowspan={byIsotope ? 2 : 1} class="material">Material</th>
        {#if byIsotope}
          {#each properties as p (p.id)}
            {@const n = coverage.columns.filter((c) => c.property === p.id).length}
            {#if n}<th scope="colgroup" colspan={n} class="property">{p.label}</th>{/if}
          {/each}
        {:else}
          {#each coverage.columns as c (c.property)}
            <th scope="col" class="property"><abbr title={info.get(c.property)?.label}>{info.get(c.property)?.label}</abbr></th>
          {/each}
        {/if}
        <th scope="col" rowspan={byIsotope ? 2 : 1} class="total">All</th>
      </tr>
      {#if byIsotope}
        <tr>
          {#each coverage.columns as c (`${c.property}-${c.isotope}`)}
            <th scope="col" class="isotope">{c.isotope}</th>
          {/each}
        </tr>
      {/if}
    </thead>
    {#each groups as { group, rows } (group)}
      <tbody>
        <tr class="group"><th scope="rowgroup" colspan={coverage.columns.length + 2}>{group}</th></tr>
        {#each rows as row (row.material)}
          <tr>
            <th scope="row" class="material">{row.name}</th>
            {#each row.cells as cell, k (k)}
              {@const c = coverage.columns[k]!}
              {@const what = `${row.name}, ${info.get(c.property)?.label ?? c.property}${c.isotope ? `, ${c.isotope}` : ''}`}
              <td class="s{coverageStep(cell.records)}" class:start={byIsotope && coverage.columns[k - 1]?.property !== c.property}>
                {#if cell.records && filters}
                  <a href="{resolve('/')}{cellAddress(filters, row.material, c, cell, properties)}" aria-label="{what}: {cell.records} {cell.records === 1 ? 'record' : 'records'}, in the explorer">{cell.records}</a>
                {:else if cell.records}
                  {cell.records}
                {:else}
                  <a class="none" href="{resolve('/contribute')}{wizardAddress({ property: c.property, material: row.material, isotope: c.isotope ?? undefined })}" aria-label="{what}: no record. Contribute one"
                    ><span aria-hidden="true">+</span></a
                  >
                {/if}
              </td>
            {/each}
            <td class="total">{row.records}</td>
          </tr>
        {/each}
      </tbody>
    {/each}
  </table>
</div>

<style>
  .tools {
    margin: 8px 0 0;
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
  .legend {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 4px 14px;
    margin: 8px 0;
    color: var(--ink-2);
    font-size: 14px;
  }
  .key {
    display: inline-flex;
    align-items: center;
    gap: 5px;
  }
  .swatch {
    width: 16px;
    height: 16px;
    border: 1px solid var(--rule);
    border-radius: 3px;
  }
  .scroll {
    width: fit-content;
    max-width: 100%;
    overflow: auto;
    max-height: 75vh;
    border: 1px solid var(--rule);
    border-radius: 4px;
  }
  table {
    border-collapse: separate;
    border-spacing: 0;
    font-size: 14px;
    font-variant-numeric: tabular-nums;
  }
  thead th {
    position: sticky;
    top: 0;
    z-index: 2;
    background: var(--raised);
    color: var(--ink-2);
    font-weight: 600;
  }
  thead tr:nth-child(2) th {
    top: 29px;
  }
  th,
  td {
    padding: 0;
    border-bottom: 1px solid var(--page);
    border-right: 2px solid var(--page);
  }
  thead th {
    height: 29px;
    padding: 4px 8px;
    border-bottom: 1px solid var(--rule);
    white-space: nowrap;
  }
  th.material {
    position: sticky;
    left: 0;
    z-index: 1;
    min-width: min(180px, 32vw);
    max-width: 260px;
    padding: 0 12px 0 10px;
    background: var(--raised);
    font-weight: 400;
    text-align: left;
  }
  thead th.material {
    z-index: 3;
    font-weight: 600;
  }
  th.isotope {
    font-weight: 400;
  }
  abbr {
    text-decoration: none;
  }
  .group th {
    position: sticky;
    left: 0;
    padding: 10px 10px 4px;
    background: var(--raised);
    color: var(--ink-2);
    font-size: 13px;
    font-weight: 600;
    letter-spacing: 0.02em;
    text-align: left;
    text-transform: uppercase;
  }
  td {
    min-width: 44px;
    height: 28px;
    text-align: center;
  }
  td.start {
    border-left: 4px solid var(--page);
  }
  td a {
    display: block;
    line-height: 28px;
    color: inherit;
    text-decoration: none;
  }
  td a:hover {
    text-decoration: underline;
  }
  td a.none span {
    color: transparent;
  }
  td a.none:hover span,
  td a.none:focus-visible span {
    color: var(--ink-2);
  }
  td.total {
    padding: 0 10px;
    color: var(--ink-2);
    text-align: right;
  }
  th.total {
    text-align: right;
  }
  .s0,
  .swatch.s0 {
    background: var(--raised);
  }
  .s1,
  .swatch.s1 {
    background: var(--accent-wash);
    color: var(--ink);
  }
  .s2,
  .swatch.s2 {
    background: var(--year-1);
    color: var(--ink);
  }
  .s3,
  .swatch.s3 {
    background: var(--year-3);
    color: var(--on-year-3);
  }
  .s4,
  .swatch.s4 {
    background: var(--year-5);
    color: var(--page);
  }
  .s5,
  .swatch.s5 {
    background: var(--year-6);
    color: var(--page);
    font-weight: 600;
  }
</style>
