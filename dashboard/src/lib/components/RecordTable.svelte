<script lang="ts">
  import type { Entry } from '#lib/data/entries.ts';
  import { energy, number, range } from '#lib/format.ts';

  interface Props {
    entries: Entry[];
    unit: string;
    /** record id -> colour */
    colours: Map<string, string>;
    /** how the record differs from the other database, if it does */
    tag: (id: string) => string | null;
    selected: string | null;
    onselect: (id: string) => void;
    onhover: (id: string | null) => void;
  }
  let { entries, unit, colours, tag, selected, onselect, onhover }: Props = $props();
</script>

<div class="scroll">
  <table>
    <thead>
      <tr>
        <th>Source</th>
        <th>Material</th>
        <th>Isotope</th>
        <th class="n">Pre-exponential ({unit})</th>
        <th class="n">Energy (eV)</th>
        <th class="n">Range (K)</th>
        <th>Status</th>
      </tr>
    </thead>
    <tbody onpointerleave={() => onhover(null)}>
      {#each entries as e (e.id)}
        <!-- the button of the first cell does the same for the keyboard: its click bubbles to the row -->
        <tr class:selected={e.id === selected} onclick={() => onselect(e.id)} onpointerenter={() => onhover(e.id)}>
          <td>
            <span class="swatch" style:background={colours.get(e.id)}></span>
            <button type="button" aria-pressed={e.id === selected}>{e.label}</button>
          </td>
          <td>{e.material}</td>
          <td>{e.record.isotope}</td>
          <td class="n">{number(e.preExp)}</td>
          <td class="n">{energy(e.energy)}</td>
          <td class="n">{range(e.range)}</td>
          <td>
            <span class="tag {e.status}">{e.status}</span>
            {#if e.points}<span class="tag">{e.points.T.length} points</span>{/if}
            {#if tag(e.id)}<span class="tag changed">{tag(e.id)}</span>{/if}
          </td>
        </tr>
      {/each}
    </tbody>
  </table>
</div>

<style>
  /* scrolls in its own frame, so that the plot stays in view */
  .scroll {
    max-height: 520px;
    overflow: auto;
  }
  table {
    width: 100%;
    border-collapse: collapse;
    font-variant-numeric: tabular-nums;
  }
  th,
  td {
    padding: 7px 16px 7px 0;
    border-bottom: 1px solid var(--rule-2);
    text-align: left;
    white-space: nowrap;
  }
  th {
    position: sticky;
    top: 0;
    background: var(--page);
    border-color: var(--rule);
    color: var(--ink-2);
    font-size: 14px;
    font-weight: 500;
  }
  .n {
    padding-right: 28px;
    text-align: right;
  }
  tbody tr {
    cursor: pointer;
  }
  tbody tr:hover {
    background: var(--sunken);
  }
  tbody tr.selected {
    background: var(--accent-wash);
  }
  tr.selected .tag {
    background: var(--page);
  }
  .swatch {
    display: inline-block;
    width: 10px;
    height: 10px;
    margin: 0 8px 0 4px;
    border-radius: 50%;
  }
  td button {
    padding: 0;
    border: 0;
    background: none;
    text-align: left;
  }
</style>
