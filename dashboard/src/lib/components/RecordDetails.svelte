<script lang="ts">
  // Everything HTM knows of a record, below its title
  import type { Entry } from '#lib/data/entries.ts';
  import type { Interval } from '#lib/data/types.ts';
  import { bandFactors } from '#lib/arrhenius.ts';
  import { capital, energy, meaning, number, range } from '#lib/format.ts';
  import HelpLink from './HelpLink.svelte';
  import Reported from './Reported.svelte';

  interface Props {
    entry: Entry;
    /** loading the record in Python, when a release holds it */
    snippet: boolean;
    /** address of another record */
    link: (id: string) => string;
  }
  let { entry, snippet, link }: Props = $props();
  const record = $derived(entry.record);
  const curation = $derived(record.curation);
  const constant = $derived(record.normalized.selected === 'constant');
  const steps = $derived(record.transformations ?? []);
  // HTM's choices that are not one of the steps, such as fitting the points
  const choices = $derived((record.htm_assumptions ?? []).filter((a) => !steps.some((s) => s.op === a.op)));
  const sample = $derived.by(() => {
    const s = record.sample;
    const composition = Object.entries(s?.composition ?? {}).map(([element, x]) => `${element} ${x}`);
    return [s?.form, s?.purity, s?.surface, composition.join(', ')].filter(Boolean).join('; ');
  });
  const uncertainty = $derived(record.normalized.uncertainty);
  // the widest of the band over the range of the law
  const factor = $derived.by(() => {
    const { band } = entry;
    if (band?.from !== 'fit' || !entry.range) return null;
    return Math.max(...entry.range.map((T) => bandFactors(band, T)[1]));
  });
  const python = $derived.by(() => {
    const T = entry.range ? Math.round((entry.range[0] + entry.range[1]) / 2) : 600;
    return [
      'import h_transport_materials as htm',
      '',
      `prop = htm.get("${entry.id}")`,
      `prop.value(${T} * htm.ureg.K)`,
      'prop.record["reported"]  # as printed'
    ].join('\n');
  });

  const NAMES: { [op: string]: string } = { htm_refit: 'Fit of the data points', derived: 'Computed from other records' };
  const name = (op: string) => NAMES[op] ?? capital(op.replaceAll('_', ' '));
  const parameters = (params: object | undefined) =>
    Object.entries(params ?? {})
      .map(([key, v]) => `${key.replaceAll('_', ' ')}: ${typeof v === 'object' ? JSON.stringify(v) : v}`)
      .join(', ');

  let copied = $state(false);
  async function copy() {
    try {
      await navigator.clipboard.writeText(python);
      copied = true;
      setTimeout(() => (copied = false), 1500);
    } catch {
      // not allowed: the text can still be selected
    }
  }
</script>

{#snippet between(u: Interval | undefined, text: (v: number) => string)}
  {#if u}, <span class="quiet">from {text(u.low)} to {text(u.high)} ({meaning(u.meaning)})</span>{/if}
{/snippet}

<section>
  <h3>Normalised values</h3>
  <dl>
    {#if constant}
      <dt>Value</dt>
      <dd>{number(entry.preExp)} {entry.unit}{@render between(uncertainty?.value, number)}</dd>
      <dt>At</dt>
      <dd>{range(entry.range)} K</dd>
    {:else}
      <dt>Pre-exponential</dt>
      <dd>{number(entry.preExp)} {entry.unit}{@render between(uncertainty?.pre_exp, number)}</dd>
      <dt>Energy</dt>
      <dd>{energy(entry.energy)} eV{@render between(uncertainty?.act_energy, energy)}</dd>
      <dt>Range</dt>
      <dd>{range(entry.range)}{entry.range ? ' K' : ''}</dd>
      {#if entry.band?.from === 'fit' && factor}
        <dt>Fit</dt>
        <dd>
          known within a factor {number(factor)} over the range
          <span class="quiet">(95% band, from the scatter of {entry.band.n} points)</span>
          <HelpLink to="uncertainty" about="error bars and bands" />
        </dd>
      {:else if entry.band?.from === 'paper'}
        <dt>Whole law</dt>
        <dd>
          from {number(entry.band.low)} to {number(entry.band.high)} times the value
          <span class="quiet">({meaning(entry.band.meaning)})</span>
        </dd>
      {/if}
    {/if}
  </dl>
</section>

<section>
  <h3>As published</h3>
  <Reported {entry} {link} />
  {#if sample || (record.method && record.method !== 'unknown')}
    <dl class="more">
      {#if record.method && record.method !== 'unknown'}
        <dt>Method</dt>
        <dd>{record.method.replaceAll('-', ' ')}</dd>
      {/if}
      {#if sample}
        <dt>Sample</dt>
        <dd>{sample}</dd>
      {/if}
    </dl>
  {/if}
</section>

<section>
  <h3>What HTM did <HelpLink to="choices" about="HTM's choices" /></h3>
  {#each steps as step}
    <p class="step">
      {name(step.op)}
      <span class="tag">{step.origin === 'htm' ? "HTM's choice" : 'from the paper'}</span><br />
      {#if parameters(step.params)}{parameters(step.params)}<br />{/if}
      <span class="quiet">{step.rationale}</span>
    </p>
  {/each}
  {#each choices as choice}
    <p class="step">
      {name(choice.op)} <span class="tag">HTM's choice</span><br />
      <span class="quiet">{choice.rationale}</span>
    </p>
  {/each}
  {#if !steps.length && !choices.length}<p class="quiet">Unit conversion only.</p>{/if}
</section>

{#if record.note}
  <section>
    <h3>Note</h3>
    <p>{record.note}</p>
  </section>
{/if}

{#if curation.verifications?.length}
  <section>
    <h3>Checks against the paper</h3>
    {#each curation.verifications as check}
      <p class="step">{check.date}, by {check.by}{#if check.note}<br /><span class="quiet">{check.note}</span>{/if}</p>
    {/each}
  </section>
{/if}

{#if curation.flags?.length}
  <section>
    <h3>Open questions <HelpLink to="checked" about="whether records are checked" /></h3>
    <ul>
      {#each curation.flags as flag}<li>{flag}</li>{/each}
    </ul>
  </section>
{/if}

{#if curation.errata?.length}
  <section>
    <h3>Corrections</h3>
    <ul>
      {#each curation.errata as erratum}<li>{erratum}</li>{/each}
    </ul>
  </section>
{/if}

{#if snippet}
  <section>
    <div class="title">
      <h3>In Python</h3>
      <button class="link" type="button" onclick={copy}>{copied ? 'Copied' : 'Copy'}</button>
    </div>
    <pre><code>{python}</code></pre>
  </section>
{/if}

<style>
  section {
    padding-top: 12px;
    border-top: 1px solid var(--rule);
  }
  h3 {
    margin-bottom: 6px;
    font-size: 16px;
    font-weight: 600;
  }
  .more {
    margin-top: 4px;
  }
  .step + .step {
    margin-top: 8px;
  }
  ul {
    margin: 0;
    padding-left: 18px;
  }
  .title {
    display: flex;
    justify-content: space-between;
    align-items: baseline;
  }
  pre {
    margin: 0;
    padding: 10px 12px;
    overflow-x: auto;
    border-radius: 4px;
    background: var(--sunken);
  }
</style>
