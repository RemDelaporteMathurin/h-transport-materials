<script lang="ts">
  import type { Entry } from '#lib/data/entries.ts';
  import type { PropertyInfo } from '#lib/data/types.ts';
  import type { Difference } from '#lib/explorer.svelte.ts';
  import { capital, energy, number, range } from '#lib/format.ts';
  import { siteFile } from '#lib/links.ts';

  interface Props {
    entry: Entry;
    property: PropertyInfo;
    difference: Difference | null;
    /** the main branch is shown, rather than the release */
    main: boolean;
    release: string;
    onswitch: (main: boolean) => void;
    onclose: () => void;
  }
  let { entry, property, difference, main, release, onswitch, onclose }: Props = $props();
  const record = $derived(entry.record);
  const reported = $derived(record.reported);
  const doi = $derived(record.source.doi ?? entry.source.doi);
</script>

<aside aria-label="Record">
  <div class="head">
    <div>
      <h2>{entry.label}</h2>
      <p>{property.label}, {entry.material}, {record.isotope}</p>
    </div>
    <button class="button" type="button" onclick={onclose}>Close</button>
  </div>

  <p class="quiet">
    {entry.source.title}{entry.source.journal ? `. ${entry.source.journal}` : ''}.
    {#if doi}<a href="https://doi.org/{doi}" rel="external">{doi}</a>{/if}
  </p>
  <p>
    <span class="tag {entry.status}">{entry.status}</span>
    <code>{entry.id}</code>
  </p>

  {#if difference}
    <p class="difference">
      {#if difference === 'added'}
        Added on main after release {release}: not released yet, and without a page of its own.
      {:else if difference === 'removed'}
        This record is in release {release} and no longer on main.
      {:else if main}
        Changed since release {release}. This is the record as it is on main, not released yet.
        <button class="link" type="button" onclick={() => onswitch(false)}>Show the released record</button>
      {:else}
        Changed on main since release {release}. The change is not released yet.
        <button class="link" type="button" onclick={() => onswitch(true)}>Show it as it is on main</button>
      {/if}
    </p>
  {/if}

  <section>
    <h3>Normalised values</h3>
    <dl>
      <dt>Pre-exponential</dt>
      <dd>{number(entry.preExp)} {entry.unit}</dd>
      <dt>Energy</dt>
      <dd>{energy(entry.energy)} eV</dd>
      <dt>Range</dt>
      <dd>{range(entry.range)}{entry.range ? ' K' : ''}</dd>
    </dl>
  </section>

  <section>
    <h3>As published</h3>
    {#if reported.form === 'arrhenius'}
      <dl>
        <dt>Pre-exponential</dt>
        <dd>{reported.pre_exp.value} {reported.pre_exp.unit}</dd>
        <dt>Energy</dt>
        <dd>{reported.act_energy.value} {reported.act_energy.unit}</dd>
        <dt>Range</dt>
        <dd>
          {reported.range ? `${reported.range.value.join(' to ')} ${reported.range.unit ?? 'K'}` : 'not given in the paper'}
        </dd>
      </dl>
    {:else}
      <p class="quiet">Reported as: {reported.form.replace('_', ' ')}.</p>
    {/if}
  </section>

  <section>
    <h3>What HTM did</h3>
    {#each record.transformations ?? [] as step}
      <p class="step">
        {capital(step.op.replaceAll('_', ' '))}
        <span class="tag">{step.origin === 'htm' ? "HTM's choice" : 'from the paper'}</span><br />
        <span class="quiet">{step.rationale}</span>
      </p>
    {:else}
      <p class="quiet">
        {record.normalized.selected === 'htm_refit' ? 'Fitted the data points.' : 'Unit conversion only.'}
      </p>
    {/each}
  </section>

  {#if record.note}
    <section>
      <h3>Note</h3>
      <p>{record.note}</p>
    </section>
  {/if}

  {#if difference !== 'added'}
    <a class="button" href={siteFile(`records/${entry.file}/`)} rel="external">
      Record page{difference === 'changed' && main ? ` (release ${release})` : ''}
    </a>
  {/if}
</aside>

<style>
  aside {
    display: grid;
    align-content: start;
    gap: 16px;
    overflow-wrap: anywhere;
  }
  .head {
    display: flex;
    align-items: start;
    justify-content: space-between;
    gap: 12px;
  }
  h2 {
    font-size: 21px;
    font-weight: 650;
    line-height: 1.2;
  }
  .difference {
    padding: 8px 12px;
    border-radius: 4px;
    background: var(--caution-wash);
  }
  h3 {
    margin-bottom: 6px;
    padding-top: 12px;
    border-top: 1px solid var(--rule);
    font-size: 16px;
    font-weight: 600;
  }
  dl {
    display: grid;
    grid-template-columns: max-content 1fr;
    gap: 4px 16px;
    margin: 0;
    font-variant-numeric: tabular-nums;
  }
  dt {
    color: var(--ink-2);
  }
  dd {
    margin: 0;
  }
  .step + .step {
    margin-top: 8px;
  }
  .button {
    justify-self: start;
  }
</style>
