<script lang="ts">
  // What the paper prints, for each form of a record
  import type { Entry } from '#lib/data/entries.ts';
  import { exact, meaning, uncertainty, unit } from '#lib/format.ts';
  import type { Axis, Quantity, Range, Uncertainty } from '#lib/data/schema/record.d.ts';

  let { entry, link }: { entry: Entry; link: (id: string) => string } = $props();
  const reported = $derived(entry.record.reported);
  const discrepancy = $derived(
    entry.record.normalized.selected === 'constant' ? null : entry.record.normalized.fit_discrepancy
  );

  const span = (r: Range | null | undefined) => (r ? `${r.value.map(exact).join(' to ')} ${unit(r.unit ?? 'K')}` : 'not given in the paper');
  const axis = (a: Axis) => {
    const scale = a.scale && a.scale !== 'linear' ? `${a.scale} of ` : '';
    const quantity = a.quantity === 'inverse_temperature' ? `${a.factor ?? 1}/T` : a.quantity;
    return `${scale}${quantity} (${unit(a.unit)})`;
  };
</script>

{#snippet plusminus(u: Uncertainty | null | undefined)}
  {#if u}{uncertainty(u)} <span class="quiet">({meaning(u.meaning)}{u.note ? `; ${u.note}` : ''})</span>{/if}
{/snippet}

{#snippet quantity(q: Quantity)}
  {exact(q.value)}
  {unit(q.unit)}
  {#if q.unit_as_printed}<span class="quiet">(printed: {q.unit_as_printed})</span>{/if}
{/snippet}

{#snippet law(fit: Extract<typeof reported, { form: 'arrhenius' | 'log_linear' }> | { form: 'arrhenius'; pre_exp: Quantity; act_energy: Quantity; range?: Range | null; pre_exp_uncertainty?: Uncertainty | null; act_energy_uncertainty?: Uncertainty | null; value_uncertainty?: Uncertainty | null })}
  {#if fit.form === 'arrhenius'}
    <dt>Pre-exponential</dt>
    <dd>{@render quantity(fit.pre_exp)} {@render plusminus(fit.pre_exp_uncertainty)}</dd>
    <dt>Energy</dt>
    <dd>{@render quantity(fit.act_energy)} {@render plusminus(fit.act_energy_uncertainty)}</dd>
  {:else}
    <dt>Law</dt>
    <dd>
      {#if fit.base === '10'}log<sub>10</sub>{:else}ln{/if}(y / ({unit(fit.y_unit)})) = {exact(fit.intercept)}
      {#if fit.slope}+ ({@render quantity(fit.slope)}) / T
      {:else if fit.act_energy}− ({@render quantity(fit.act_energy)}) / RT{/if}
    </dd>
    {#if fit.intercept_uncertainty}
      <dt>Constant term</dt>
      <dd>{@render plusminus(fit.intercept_uncertainty)}</dd>
    {/if}
    {#if fit.slope_uncertainty ?? fit.act_energy_uncertainty}
      <dt>{fit.slope ? 'Slope' : 'Energy'}</dt>
      <dd>{@render plusminus(fit.slope_uncertainty ?? fit.act_energy_uncertainty)}</dd>
    {/if}
  {/if}
  {#if fit.value_uncertainty}
    <dt>Whole law</dt>
    <dd>{@render plusminus(fit.value_uncertainty)}</dd>
  {/if}
  <dt>Range</dt>
  <dd>{span(fit.range)}</dd>
{/snippet}

<dl>
  {#if reported.form === 'arrhenius' || reported.form === 'log_linear'}
    {@render law(reported)}
  {:else if reported.form === 'constant'}
    <dt>Value</dt>
    <dd>{@render quantity(reported.value)} {@render plusminus(reported.uncertainty)}</dd>
    <dt>At</dt>
    <dd>{@render quantity(reported.temperature)}</dd>
  {:else if reported.form === 'points'}
    <dt>Data points</dt>
    <dd>{entry.points?.T.length ?? 0}{reported.digitised_from ? `, from ${reported.digitised_from}` : ''}</dd>
    <dt>Horizontal axis</dt>
    <dd>{axis(reported.x)}</dd>
    <dt>Vertical axis</dt>
    <dd>{axis(reported.y)}</dd>
    {#if reported.y_error}
      <dt>Error bars</dt>
      <dd>{meaning(reported.y_error.meaning)}{reported.y_error.note ? `; ${reported.y_error.note}` : ''}</dd>
    {/if}
    {#if reported.author_fit}
      <dt class="part">Fit of the paper</dt>
      {@render law(reported.author_fit)}
      <dt class="part">Choice between the two</dt>
      <dt>Fit used</dt>
      <dd>
        {entry.record.normalized.selected === 'author_fit' ? "the paper's" : "HTM's fit of the points"}{discrepancy
          ? `; the two differ by up to ${Number((100 * discrepancy.max_relative).toPrecision(2))}%`
          : ''}
        {#if reported.selection_note && entry.record.normalized.selected === 'author_fit'}<br /><span class="quiet">{reported.selection_note}</span>{/if}
      </dd>
    {:else}
      <dt>Fit</dt>
      <dd>none in the paper: HTM fits the points</dd>
    {/if}
  {:else}
    <dt>Computed from</dt>
    <dd>
      {#each reported.factors as factor, k (factor.record)}
        {#if k}<br />× {/if}<a href={link(factor.record)}>{factor.record}</a>{#if (factor.power ?? 1) !== 1}<sup>{factor.power}</sup>{/if}
      {/each}
    </dd>
    <dt>By</dt>
    <dd>{reported.origin === 'htm' ? 'HTM' : 'the paper'}. <span class="quiet">{reported.rationale}</span></dd>
  {/if}
</dl>

<style>
  .part {
    grid-column: 1 / -1;
    margin-top: 6px;
    color: var(--ink);
  }
</style>
