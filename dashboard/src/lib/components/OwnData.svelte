<script lang="ts">
  // The reader's own points: added from a pasted table or a file, listed under
  // the plot, removed one by one. They stay in the browser.
  import { Dialog } from 'bits-ui';
  import X from '@lucide/svelte/icons/x';
  import { fit } from '#lib/arrhenius.ts';
  import type { Entry } from '#lib/data/entries.ts';
  import type { LawInfo, Property } from '#lib/data/types.ts';
  import { energy, number } from '#lib/format.ts';
  import { points, readTable, sample, TEMPERATURE_UNITS, type Dataset, type TemperatureUnit } from '#lib/overlay.ts';
  import { MARKER_PATHS, MARKERS } from '#lib/plot.ts';
  import HelpLink from './HelpLink.svelte';

  interface Props {
    /** every dataset, of any property */
    datasets: Dataset[];
    property: { id: Property; label: string };
    law: LawInfo;
    /** the unit of the plot */
    unit: string;
    /** the records shown: the sample data follows their mean law */
    shown: Entry[];
    /** the Arrhenius law fitted to each dataset is drawn */
    fitted: boolean;
    onfit: (fitted: boolean) => void;
    onadd: (d: Dataset) => void;
    onremove: (id: string) => void;
  }
  let { datasets, property, law, unit, shown, fitted, onfit, onadd, onremove }: Props = $props();
  const canSample = $derived(sample(shown, () => 0.5) !== null);

  const here = $derived(datasets.filter((d) => d.property === property.id && d.law === law.id));
  const elsewhere = $derived(datasets.length - here.length);

  let open = $state(false);
  let text = $state('');
  let name = $state('');
  let temperature = $state<TemperatureUnit>('K');
  let unitIndex = $state(0);
  let columns = $state<[number, number]>([0, 1]);

  const table = $derived(readTable(text));
  const width = $derived(table.rows[0]?.length ?? 0);
  const read = $derived(
    points(table, { columns, temperature, factor: law.input_units[unitIndex]?.factor ?? 1 })
  );

  function reset() {
    text = '';
    name = '';
    columns = [0, 1];
    unitIndex = 0;
  }
  async function choose(file: File | undefined) {
    if (!file) return;
    text = await file.text();
    if (!name) name = file.name.replace(/\.\w+$/, '');
  }
  function useSample() {
    const example = sample(shown);
    if (!example) return;
    text = example;
    name = 'Sample data';
    temperature = 'K';
    unitIndex = 0;
    columns = [0, 1];
  }
  function add() {
    onadd({
      id: `own-${Date.now()}`,
      name: name.trim() || 'My data',
      property: property.id,
      law: law.id,
      T: read.T,
      y: read.y
    });
    open = false;
    reset();
  }
</script>

<div class="own">
  {#each here as d, k (d.id)}
    {@const law = fitted ? fit(d.T, d.y) : null}
    <button class="chip" type="button" onclick={() => onremove(d.id)} aria-label="Remove {d.name}">
      <svg width="12" height="12" viewBox="-6 -6 12 12" aria-hidden="true"><path d={MARKER_PATHS[k % MARKERS]} /></svg>
      {d.name}
      <span class="quiet">
        {d.T.length} points{#if law}: {number(law.preExp)} {unit}, {energy(law.energy)} eV{:else if fitted}, no fit (one temperature){/if}
      </span>
      <X class="quiet" size={14} />
    </button>
  {/each}
  {#if here.length}
    <label class="fit"><input type="checkbox" checked={fitted} onchange={(e) => onfit(e.currentTarget.checked)} /> Arrhenius fit</label>
  {/if}
  <Dialog.Root bind:open>
    <Dialog.Trigger class="link">Add your data</Dialog.Trigger>
    <Dialog.Portal>
      <Dialog.Overlay class="dialog-overlay" />
      <Dialog.Content class="dialog">
        <Dialog.Title class="dialog-title">Your data on the plot</Dialog.Title>
        <Dialog.Description class="quiet">
          A table of two columns, temperature and {property.label.toLowerCase()}, pasted or from a file (CSV, TSV, text). It
          stays in this tab of the browser: nothing is sent.
        </Dialog.Description>

        <div class="paste">
          <label for="own-table">Paste the table</label>
          <button class="link" type="button" disabled={!canSample} onclick={useSample}>Sample data</button>
        </div>
        <textarea id="own-table" bind:value={text} rows="6" spellcheck="false" placeholder={'T (K), value\n600, 1.2e-9\n700, 3.4e-9'}></textarea>
        <label class="field">
          or choose a file
          <input type="file" accept=".csv,.tsv,.txt,text/csv,text/plain" onchange={(e) => choose(e.currentTarget.files?.[0])} />
        </label>

        {#if text.trim()}
          <p class="quiet" role="status">
            {table.rows.length}
            {table.rows.length === 1 ? 'row' : 'rows'} of {width} numbers{#if table.skipped.length},
              {table.skipped.length} {table.skipped.length === 1 ? 'line' : 'lines'} left out (line {table.skipped
                .slice(0, 3)
                .map((s) => s.line)
                .join(', ')}{table.skipped.length > 3 ? ', …' : ''}){/if}.
            {#if read.dropped}{read.dropped} {read.dropped === 1 ? 'point is' : 'points are'} zero or negative and not drawn.{/if}
          </p>
        {/if}

        <div class="grid">
          {#if width > 2}
            <label>
              Temperature column
              <select bind:value={columns[0]}>
                {#each { length: width }, i (i)}<option value={i}>{i + 1}</option>{/each}
              </select>
            </label>
            <label>
              Value column
              <select bind:value={columns[1]}>
                {#each { length: width }, i (i)}<option value={i}>{i + 1}</option>{/each}
              </select>
            </label>
          {/if}
          <label>
            Temperature in
            <select bind:value={temperature}>
              {#each TEMPERATURE_UNITS as u (u.id)}<option value={u.id}>{u.label}</option>{/each}
            </select>
          </label>
          <label>
            {property.label}{law.label ? ` (${law.label})` : ''} in
            <select bind:value={unitIndex}>
              {#each law.input_units as u, i (u.label)}<option value={i}>{u.label}</option>{/each}
            </select>
          </label>
          <label>
            Name
            <input type="text" bind:value={name} placeholder="My data" />
          </label>
        </div>

        <div class="actions">
          <Dialog.Close class="button">Cancel</Dialog.Close>
          <button class="button primary" type="button" disabled={!read.T.length} onclick={add}>
            Add {read.T.length || ''} {read.T.length === 1 ? 'point' : 'points'} to the plot
          </button>
        </div>
      </Dialog.Content>
    </Dialog.Portal>
  </Dialog.Root>
  <HelpLink to="own" about="comparing your own data" />
  {#if elsewhere}<span class="quiet">{elsewhere} more {elsewhere === 1 ? 'dataset' : 'datasets'} for other properties</span>{/if}
</div>

<style>
  .own {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 6px 14px;
    margin-top: 6px;
    font-size: 15px;
  }
  /* as the chips of the materials, above the plot */
  .chip {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    min-height: 28px;
    padding: 0 4px;
    border: 0;
    background: none;
    color: var(--ink);
    font: inherit;
    cursor: pointer;
  }
  .chip svg path {
    fill: var(--page);
    stroke: var(--ink);
    stroke-width: 1.8;
  }
  :global(.dialog-overlay) {
    position: fixed;
    z-index: 50;
    inset: 0;
    background: rgb(0 0 0 / 0.35);
  }
  :global(.dialog) {
    position: fixed;
    z-index: 51;
    top: 50%;
    left: 50%;
    display: grid;
    gap: 12px;
    width: min(560px, 100vw - 32px);
    max-height: calc(100vh - 32px);
    overflow-y: auto;
    padding: 20px 22px;
    border: 1px solid var(--rule);
    border-radius: 6px;
    background: var(--raised);
    box-shadow: 0 12px 40px rgb(0 0 0 / 0.25);
    transform: translate(-50%, -50%);
  }
  :global(.dialog-title) {
    font-size: 18px;
    font-weight: 600;
  }
  .paste {
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    margin-bottom: -8px;
  }
  .fit {
    display: inline-flex;
    align-items: center;
    gap: 6px;
  }
  .field {
    display: grid;
    gap: 4px;
  }
  textarea {
    width: 100%;
    padding: 6px 8px;
    border: 1px solid var(--rule);
    border-radius: 4px;
    background: var(--page);
    font-family: var(--mono, monospace);
    font-size: 14px;
  }
  .grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(200px, 1fr));
    gap: 10px 16px;
  }
  .grid label {
    display: grid;
    gap: 4px;
  }
  .grid input,
  .grid select {
    padding: 4px 6px;
    border: 1px solid var(--rule);
    border-radius: 4px;
    background: var(--page);
  }
  .actions {
    display: flex;
    justify-content: flex-end;
    gap: 10px;
  }
  .primary {
    border-color: var(--accent);
    background: var(--accent);
    color: var(--page);
  }
  .primary:disabled {
    opacity: 0.5;
  }
</style>
