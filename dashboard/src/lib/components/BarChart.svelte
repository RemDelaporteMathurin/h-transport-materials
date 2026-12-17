<script lang="ts">
  // Bars of counts, drawn in SVG with the scales of D3. When the counts change,
  // each bar glides to its new length and place, and the scale with it: the eye
  // follows what changed instead of seeing the chart blink. Bars are matched by
  // series and category, so none turns into another. The same numbers follow
  // as a table: open when the page has no script.
  import { onMount } from 'svelte';
  import { Tween } from 'svelte/motion';
  import { cubicInOut } from 'svelte/easing';
  import { scaleLinear } from 'd3-scale';
  import type { Bars } from '#lib/statistics.ts';

  interface Props {
    bars: Bars;
    /** the name of the categories, e.g. "Publication year" */
    axis: string;
    /** categories along the vertical axis, read from the top */
    horizontal?: boolean;
  }
  let { bars, axis, horizontal = false }: Props = $props();

  /** thickness of a bar, at most, and the gap between bars side by side */
  const THICK = 24;
  const GAP = 2;
  const RADIUS = 4;
  /** labels at the end of the bars: one series and few bars */
  const LABELLED = 13;
  /** milliseconds for a change of the counts */
  const GLIDE = 400;

  let mounted = $state(false);
  let width = $state(0);
  let still = $state(false);
  let hovered = $state<{ band: number; x: number; y: number } | null>(null);

  const n = $derived(bars.categories.length);
  const S = $derived(bars.series.length);
  const legend = $derived(S > 1);
  const labelled = $derived(!legend && n <= LABELLED);
  const total = $derived(bars.series.reduce((sum, s) => sum + s.values.reduce((a, b) => a + b, 0), 0));
  const largest = $derived(Math.max(0, ...bars.series.flatMap((s) => s.values)));
  /** "Number of papers"; "Number" when the series count different things */
  const counting = $derived(bars.unit === 'items' ? 'Number' : `Number of ${bars.unit}`);
  /** " papers", " paper" for one; nothing when the series count different things */
  const unit = (v: number) => (bars.unit === 'items' ? '' : ` ${v === 1 ? bars.unit.slice(0, -1) : bars.unit}`);

  // ---- what moves: in counts and in places along the categories, not in pixels,
  // so that a change of the width of the page redraws without motion ----

  interface Bar {
    /** place of its category, from 0 */
    i: number;
    /** place in its group, from 0 */
    s: number;
    v: number;
  }
  interface Geometry {
    n: number;
    S: number;
    /** end of the scale of the counts */
    max: number;
    bars: { [key: string]: Bar };
    categories: { [name: string]: number };
  }
  const key = (series: string, category: string) => `${series}\u0000${category}`;

  function target(): Geometry {
    const geometry: Geometry = {
      n,
      S,
      max: scaleLinear().domain([0, Math.max(largest, 1)]).nice(5).domain()[1]!,
      bars: {},
      categories: {}
    };
    bars.categories.forEach((c, i) => (geometry.categories[c] = i));
    bars.series.forEach((s, k) =>
      s.values.forEach((v, i) => (geometry.bars[key(s.name, bars.categories[i]!)] = { i, s: k, v }))
    );
    return geometry;
  }

  /** From one geometry to the next: a new bar grows from the baseline at its place */
  function interpolate(a: Geometry, b: Geometry) {
    return (t: number): Geometry => {
      const lerp = (x: number, y: number) => x + (y - x) * t;
      const out: Geometry = { n: lerp(a.n, b.n), S: lerp(a.S, b.S), max: lerp(a.max, b.max), bars: {}, categories: {} };
      for (const [k, to] of Object.entries(b.bars)) {
        const from = a.bars[k] ?? { ...to, v: 0 };
        out.bars[k] = { i: lerp(from.i, to.i), s: lerp(from.s, to.s), v: lerp(from.v, to.v) };
      }
      for (const [c, to] of Object.entries(b.categories)) out.categories[c] = lerp(a.categories[c] ?? to, to);
      return out;
    };
  }

  const shown = new Tween<Geometry>(target(), { duration: GLIDE, easing: cubicInOut, interpolate });
  $effect(() => {
    void shown.set(target(), { duration: mounted && !still ? GLIDE : 0 });
  });

  // ---- pixels ----

  /** the longest name of a category, roughly, in pixels: the room the labels take */
  const labels = $derived(Math.min(280, 12 + 7.2 * Math.max(0, ...bars.categories.map((c) => c.length))));
  const height = $derived(horizontal ? 64 + n * Math.max(34, 10 + (THICK - 6) * S) : 300);
  const margin = $derived(
    horizontal
      ? { top: 4, right: labelled ? 40 : 16, bottom: 46, left: labels }
      : { top: labelled ? 22 : 8, right: 8, bottom: 52, left: 52 }
  );
  const plotWidth = $derived(Math.max(0, width - margin.left - margin.right));
  const plotHeight = $derived(height - margin.top - margin.bottom);
  /** length of the axis of the counts, and of that of the categories */
  const along = $derived(horizontal ? plotWidth : plotHeight);
  const across = $derived(horizontal ? plotHeight : plotWidth);

  const g = $derived(shown.current);
  const scale = $derived(scaleLinear().domain([0, g.max]).range([0, along]));
  /** whole numbers only: these are counts */
  const ticks = $derived(scale.ticks(Math.min(5, Math.ceil(g.max))).filter(Number.isInteger));
  const step = $derived(across / Math.max(g.n, 1));
  const groupWidth = $derived(Math.min(THICK * g.S + GAP * (g.S - 1), step * 0.8));
  const barWidth = $derived(Math.max(1, (groupWidth - GAP * (g.S - 1)) / g.S));
  /** one label in every few along a crowded axis of categories (years) */
  const every = $derived(horizontal ? 1 : Math.max(1, Math.ceil(n / (plotWidth / 56))));

  /** Start of a bar across its axis, from the start of the plot */
  const offset = (b: Bar) => b.i * step + (step - groupWidth) / 2 + b.s * (barWidth + GAP);

  /** A bar with its data end rounded and its baseline end square */
  function path(b: Bar): string {
    const length = scale(b.v);
    if (length <= 0) return '';
    const r = Math.min(RADIUS, length, barWidth / 2);
    const o = offset(b);
    if (horizontal) {
      const [y0, y1, x1] = [o, o + barWidth, length];
      return `M0,${y0}H${x1 - r}Q${x1},${y0} ${x1},${y0 + r}V${y1 - r}Q${x1},${y1} ${x1 - r},${y1}H0Z`;
    }
    const [x0, x1, y] = [o, o + barWidth, plotHeight - length];
    return `M${x0},${plotHeight}V${y + r}Q${x0},${y} ${x0 + r},${y}H${x1 - r}Q${x1},${y} ${x1},${y + r}V${plotHeight}Z`;
  }

  onMount(() => {
    mounted = true;
    const motion = matchMedia('(prefers-reduced-motion: reduce)');
    still = motion.matches;
    const changed = () => (still = motion.matches);
    motion.addEventListener('change', changed);
    return () => motion.removeEventListener('change', changed);
  });

  /** The band of categories under the pointer: the whole band answers, not only its thin bars */
  function point(event: PointerEvent) {
    const box = (event.currentTarget as SVGRectElement).getBoundingClientRect();
    const [x, y] = [event.clientX - box.left, event.clientY - box.top];
    const band = Math.floor((horizontal ? y : x) / (across / n));
    hovered = band >= 0 && band < n ? { band, x: x + margin.left, y: y + margin.top } : null;
  }
</script>

{#if total === 0}<p class="quiet">Nothing to count for these choices.</p>{/if}
{#if legend && total > 0}
  <ul class="legend" class:gone={!mounted}>
    {#each bars.series as s (s.name)}<li><span class="swatch" style:background={s.colour}></span>{s.name}</li>{/each}
  </ul>
{/if}
<div
  class="chart"
  class:gone={!mounted || total === 0}
  style:height="{height}px"
  bind:clientWidth={width}
  role="img"
  aria-label="{axis}: {counting.toLowerCase()}. The table below gives the same numbers."
>
  {#if width}
    <svg {width} {height} aria-hidden="true">
      <g transform="translate({margin.left},{margin.top})">
        {#if hovered}
          {@const at = hovered.band * (across / n)}
          {#if horizontal}
            <rect class="band" x="0" y={at} width={plotWidth} height={across / n} />
          {:else}
            <rect class="band" x={at} y="0" width={across / n} height={plotHeight} />
          {/if}
        {/if}

        <!-- the scale of the counts: hairlines, and their numbers -->
        {#each ticks as t (t)}
          {#if horizontal}
            <line class="grid" x1={scale(t)} x2={scale(t)} y1="0" y2={plotHeight} />
            <text class="tick" x={scale(t)} y={plotHeight + 18} text-anchor="middle">{t}</text>
          {:else}
            <line class="grid" x1="0" x2={plotWidth} y1={plotHeight - scale(t)} y2={plotHeight - scale(t)} />
            <text class="tick" x="-8" y={plotHeight - scale(t)} dy="0.32em" text-anchor="end">{t}</text>
          {/if}
        {/each}
        {#if horizontal}
          <text class="title" x={plotWidth / 2} y={plotHeight + 40} text-anchor="middle">{counting}</text>
        {:else}
          <text class="title" transform="translate({-40},{plotHeight / 2}) rotate(-90)" text-anchor="middle">{counting}</text>
        {/if}

        {#each bars.series as s (s.name)}
          {#each bars.categories as c (c)}
            {@const b = g.bars[key(s.name, c)]}
            {#if b}<path d={path(b)} fill={s.colour} />{/if}
          {/each}
        {/each}

        {#if labelled}
          {@const only = bars.series[0]!}
          {#each bars.categories as c, k (c)}
            {@const b = g.bars[key(only.name, c)]}
            {#if b}
              {@const end = scale(b.v)}
              {@const middle = offset(b) + barWidth / 2}
              {#if horizontal}
                <text class="value" x={end + 5} y={middle} dy="0.32em">{only.values[k]}</text>
              {:else}
                <text class="value" x={middle} y={plotHeight - end - 6} text-anchor="middle">{only.values[k]}</text>
              {/if}
            {/if}
          {/each}
        {/if}

        <!-- the axis of the categories: the baseline, and their names -->
        {#if horizontal}
          <line class="base" x1="0" x2="0" y1="0" y2={plotHeight} />
        {:else}
          <line class="base" x1="0" x2={plotWidth} y1={plotHeight} y2={plotHeight} />
        {/if}
        {#each bars.categories as c, k (c)}
          {@const middle = ((g.categories[c] ?? k) + 0.5) * step}
          {#if horizontal}
            <text class="category" x="-8" y={middle} dy="0.32em" text-anchor="end">{c}</text>
          {:else if k % every === 0}
            <text class="category" x={middle} y={plotHeight + 18} text-anchor="middle">{c}</text>
          {/if}
        {/each}
        {#if !horizontal}
          <text class="title" x={plotWidth / 2} y={plotHeight + 44} text-anchor="middle">{axis}</text>
        {/if}

        <!-- svelte-ignore a11y_no_static_element_interactions (the pointer only adds a label: the table gives the same numbers) -->
        <rect class="catch" width={plotWidth} height={plotHeight} onpointermove={point} onpointerleave={() => (hovered = null)} />
      </g>
    </svg>
  {/if}
  {#if hovered}
    <div
      class="tip"
      style:left="{Math.max(0, Math.min(hovered.x + 14, width - 220))}px"
      style:top="{Math.max(0, Math.min(hovered.y + 14, height - 40 - 22 * S))}px"
    >
      <b>{bars.categories[hovered.band]}</b>
      {#each bars.series as s (s.name)}
        <div>
          {#if legend}<span class="swatch" style:background={s.colour}></span>{`${s.name}: `}{/if}{s.values[hovered.band]}{unit(s.values[hovered.band] ?? 0)}
        </div>
      {/each}
    </div>
  {/if}
</div>
<details open={!mounted} hidden={total === 0}>
  <summary>The numbers</summary>
  <div class="scroll">
    <table>
      <thead>
        <tr>
          <th scope="col">{axis}</th>
          {#each bars.series as s (s.name)}<th scope="col" class="n">{legend ? s.name : counting}</th>{/each}
        </tr>
      </thead>
      <tbody>
        {#each bars.categories as c, k (c)}
          <tr>
            <th scope="row">{c}</th>
            {#each bars.series as s (s.name)}<td class="n">{s.values[k]}</td>{/each}
          </tr>
        {/each}
      </tbody>
    </table>
  </div>
</details>

<style>
  .chart {
    position: relative;
    width: 100%;
    margin-top: 8px;
  }
  /* without a script the chart is not drawn: the table stands for it */
  .gone {
    display: none;
  }
  svg {
    display: block;
    overflow: visible;
    font-size: 13px;
  }
  .grid {
    stroke: var(--rule-2);
    shape-rendering: crispEdges;
  }
  .base {
    stroke: var(--ink-2);
    shape-rendering: crispEdges;
  }
  .band {
    fill: var(--sunken);
  }
  .tick,
  .value {
    fill: var(--ink-2);
    font-variant-numeric: tabular-nums;
  }
  .category {
    fill: var(--ink);
  }
  .title {
    fill: var(--ink-2);
    font-size: 14px;
  }
  .catch {
    fill: transparent;
  }
  .legend {
    display: flex;
    flex-wrap: wrap;
    gap: 4px 18px;
    margin: 8px 0 0;
    padding: 0;
    list-style: none;
    font-size: 14px;
  }
  .swatch {
    display: inline-block;
    width: 10px;
    height: 10px;
    margin-right: 6px;
    border-radius: 2px;
  }
  .tip {
    position: absolute;
    z-index: 5;
    min-width: 120px;
    padding: 6px 10px;
    border: 1px solid var(--rule);
    border-radius: 4px;
    background: var(--raised);
    box-shadow: 0 4px 14px rgb(0 0 0 / 0.12);
    font-size: 14px;
    line-height: 1.4;
    pointer-events: none;
    white-space: nowrap;
  }
  details {
    margin-top: 4px;
    font-size: 15px;
  }
  summary {
    color: var(--ink-2);
    cursor: pointer;
  }
  .scroll {
    max-height: 360px;
    overflow: auto;
  }
  table {
    margin-top: 6px;
    border-collapse: collapse;
  }
  th,
  td {
    padding: 3px 14px 3px 0;
    border-bottom: 1px solid var(--rule-2);
    text-align: left;
    font-weight: 400;
  }
  thead th {
    color: var(--ink-2);
  }
  .n {
    text-align: right;
    font-variant-numeric: tabular-nums;
  }
</style>
