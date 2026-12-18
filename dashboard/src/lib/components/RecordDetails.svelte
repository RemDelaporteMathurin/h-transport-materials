<script lang="ts" module>
  const TABS: { id: SnippetKind; label: string }[] = [
    { id: 'htm', label: 'HTM' },
    { id: 'python', label: 'Python and JSON' },
    { id: 'festim', label: 'FESTIM 2' }
  ];
  /** the last tab chosen, kept from one record to the next */
  const tab = $state({ current: 'htm' as SnippetKind });
</script>

<script lang="ts">
  import Check from '@lucide/svelte/icons/check';
  import Copy from '@lucide/svelte/icons/copy';
  // Everything HTM knows of a record, below its title
  import type { Entry } from '#lib/data/entries.ts';
  import type { Interval } from '#lib/data/types.ts';
  import { bandFactors } from '#lib/arrhenius.ts';
  import { capital, energy, meaning, number, range } from '#lib/format.ts';
  import { Tabs } from 'bits-ui';
  import { onMount } from 'svelte';
  import { resolve } from '$app/paths';
  import { siteFile } from '#lib/links.ts';
  import { snippets, type SnippetKind } from '#lib/snippets.ts';
  import HelpLink from './HelpLink.svelte';
  import Reported from './Reported.svelte';

  interface Props {
    entry: Entry;
    /** the record is in the database of the Python package (not added on main) */
    inPackage: boolean;
    /** the entry comes from the database of the main branch */
    main?: boolean;
    /** address of another record */
    link: (id: string) => string;
  }
  let { entry, inPackage, main = false, link }: Props = $props();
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
  // the address of the page, whatever folder the site is served from: known
  // once in the browser (a prerendered page gives the path alone)
  let here = $state<string | null>(null);
  onMount(() => (here = location.href));
  const url = $derived.by(() => {
    const path = siteFile(main ? 'data/dev/htm-data.json' : `records/${entry.file}/record.json`);
    return here ? new URL(path, here).href : path;
  });
  const code = $derived(
    snippets(entry, { url, main, inPackage }, (property) =>
      `${resolve('/')}?property=${property}&material=${record.material}${main ? '&db=main' : ''}`
    )
  );
  const tabs = $derived(TABS.filter((t) => t.id !== 'htm' || code.htm));
  const shown = $derived(tabs.some((t) => t.id === tab.current) ? tab.current : tabs[0]!.id);
  const text = $derived(shown === 'festim' ? ('code' in code.festim ? code.festim.code : '') : (code[shown] ?? ''));

  const NAMES: { [op: string]: string } = { htm_refit: 'Fit of the data points', derived: 'Computed from other records' };
  const name = (op: string) => NAMES[op] ?? capital(op.replaceAll('_', ' '));
  const parameters = (params: object | undefined) =>
    Object.entries(params ?? {})
      .map(([key, v]) => `${key.replaceAll('_', ' ')}: ${typeof v === 'object' ? JSON.stringify(v) : v}`)
      .join(', ');

  let copied = $state(false);
  async function copy() {
    try {
      await navigator.clipboard.writeText(text);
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

<section>
  <div class="title">
    <h3>In Python</h3>
    {#if text}<button class="link" type="button" onclick={copy}>{#if copied}<Check />Copied{:else}<Copy />Copy{/if}</button>{/if}
  </div>
  <Tabs.Root value={shown} onValueChange={(v) => (tab.current = v as SnippetKind)}>
    <Tabs.List class="code-tabs" aria-label="Python">
      {#each tabs as t (t.id)}<Tabs.Trigger value={t.id}>{t.label}</Tabs.Trigger>{/each}
    </Tabs.List>
    {#each tabs as t (t.id)}
      <Tabs.Content value={t.id}>
        {#if t.id === 'festim' && 'note' in code.festim}
          <p>{code.festim.note}</p>
          <p>{#each code.festim.links as l, i (l.href)}{#if i}{', '}{/if}<a href={l.href}>{l.label}</a>{/each}</p>
        {:else}
          <pre><code>{t.id === 'festim' ? ('code' in code.festim ? code.festim.code : '') : code[t.id]}</code></pre>
        {/if}
        {#if t.id === 'htm'}
          <p class="quiet more">The database of the installed package: <code>pip install h-transport-materials</code>.</p>
        {:else if t.id === 'python'}
          <p class="quiet more">The standard library only, no package to install.</p>
        {/if}
      </Tabs.Content>
    {/each}
  </Tabs.Root>
</section>

<style>
  section {
    min-width: 0; /* a long line of code scrolls rather than widening the column */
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
  :global(.code-tabs) {
    display: flex;
    gap: 2px;
    margin-bottom: 8px;
    border-bottom: 1px solid var(--rule);
  }
  :global(.code-tabs button) {
    margin-bottom: -1px;
    padding: 4px 10px;
    border: 0;
    border-bottom: 2px solid transparent;
    background: none;
    color: var(--ink-2);
    font: inherit;
    font-size: 14px;
    cursor: pointer;
  }
  :global(.code-tabs button[data-state='active']) {
    border-bottom-color: var(--accent);
    color: var(--ink);
    font-weight: 600;
  }
  pre {
    margin: 0;
    padding: 10px 12px;
    overflow-x: auto;
    border-radius: 4px;
    background: var(--sunken);
  }
</style>
