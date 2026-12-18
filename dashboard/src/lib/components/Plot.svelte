<script lang="ts">
  // The plot of the explorer and of the record pages: SVG placed with the scales
  // of D3. Records are drawn by id: when the selection changes, those that stay
  // glide with the axes to their new place, new ones fade in and those taken
  // away fade out, instead of the whole plot being redrawn. A change of what the
  // axes mean (property, unit, T or 1000/T) redraws at once.
  import { onMount, untrack } from 'svelte';
  import { fade } from 'svelte/transition';
  import { Tween } from 'svelte/motion';
  import { cubicInOut } from 'svelte/easing';
  import { scaleLinear, scaleLog } from 'd3-scale';
  import ImageDown from '@lucide/svelte/icons/image-down';
  import ZoomOut from '@lucide/svelte/icons/zoom-out';
  import type { Mean, Spread } from '#lib/arrhenius.ts';
  import type { Entry } from '#lib/data/entries.ts';
  import type { PropertyInfo } from '#lib/data/types.ts';
  import type { Dataset } from '#lib/overlay.ts';
  import { extent, layers, logTicks, MARKER_PATHS, nearest, type Area, type Domain, type Target } from '#lib/plot.ts';

  interface Props {
    entries: Entry[];
    property: PropertyInfo;
    unit: string;
    /** record id -> colour, as a CSS variable */
    colours: Map<string, string>;
    mean: Mean | null;
    /** spread of the records shown, in pieces */
    spread?: Spread[][];
    inverse: boolean;
    showPoints: boolean;
    /** the record drawn in front of the others */
    focus: string | null;
    onselect?: (id: string) => void;
    /** a table of the same records follows */
    table?: boolean;
    /** the reader's own points, drawn over the records */
    own?: Dataset[];
    /** with the Arrhenius law fitted to each */
    ownFit?: boolean;
  }
  let {
    entries,
    property,
    unit,
    colours,
    mean,
    spread = [],
    inverse,
    showPoints,
    focus,
    onselect,
    table = true,
    own = [],
    ownFit = false
  }: Props = $props();

  /** milliseconds for the axes to reach a new range, and for records to fade */
  const GLIDE = 450;
  const FADE = 250;
  const MARGIN = { top: 12, right: 16, bottom: 52, left: 78 };
  /** for the clipping path: one page may hold several plots */
  const uid = $props.id();

  let width = $state(0);
  let height = $state(0);
  let still = $state(false);
  let mounted = $state(false);
  let svg = $state<SVGSVGElement>();

  const drawn = $derived(layers(entries, colours, { inverse, showPoints, focus, mean, spread, unit, own, ownFit }));
  const plotWidth = $derived(Math.max(0, width - MARGIN.left - MARGIN.right));
  const plotHeight = $derived(Math.max(0, height - MARGIN.top - MARGIN.bottom));

  // ---- the range of the axes: what the reader zoomed to, or everything drawn ----

  /** what the axes mean: the zoom is kept as long as it does not change */
  const meaning = $derived(`${property.id} ${unit} ${inverse}`);
  let zoom = $state<{ meaning: string; domain: Domain } | null>(null);
  const zoomed = $derived(zoom?.meaning === meaning ? zoom.domain : null);
  const wanted = $derived<Domain>(zoomed ?? extent(drawn) ?? { x: inverse ? [0.5, 3.5] : [300, 2000], y: [1e-12, 1e-6] });

  /** the range in the units it moves in: T or 1000/T, and powers of ten */
  type Range = [number, number, number, number];
  const toRange = (d: Domain): Range => [d.x[0], d.x[1], Math.log10(d.y[0]), Math.log10(d.y[1])];
  const range = new Tween<Range>(untrack(() => toRange(wanted)), { duration: GLIDE, easing: cubicInOut });
  let last = '';
  /** how long records take to fade in or out: none when the plot is redrawn at once */
  let fading = $state(0);
  $effect(() => {
    const target = toRange(wanted);
    const glide = mounted && !still && meaning === last;
    last = meaning;
    fading = glide ? FADE : 0;
    void range.set(target, { duration: glide ? GLIDE : 0 });
  });

  const x = $derived(scaleLinear().domain([range.current[0], range.current[1]]).range([0, plotWidth]));
  const y = $derived(
    scaleLog()
      .domain([10 ** range.current[2], 10 ** range.current[3]])
      .range([plotHeight, 0])
  );
  const xTicks = $derived(x.ticks(Math.max(2, Math.round(plotWidth / 90))));
  const xFormat = $derived(x.tickFormat(Math.max(2, Math.round(plotWidth / 90))));
  const yTicks = $derived(logTicks([10 ** range.current[2], 10 ** range.current[3]]));

  /** An SVG path through the points that can be drawn on a logarithmic axis */
  function line(xs: number[], ys: (number | null)[], close = false): string {
    let d = '';
    let pen = false;
    for (const [k, xv] of xs.entries()) {
      const yv = ys[k];
      if (yv === null || yv === undefined || !(yv > 0) || !Number.isFinite(xv)) {
        pen = false;
        continue;
      }
      d += `${pen ? 'L' : 'M'}${x(xv).toFixed(1)},${y(yv).toFixed(1)}`;
      pen = true;
    }
    return d && close ? `${d}Z` : d;
  }
  const area = (a: Area) => line(a.x, a.y, true);
  function diamond(px: number, py: number, r: number): string {
    const [a, b] = [px.toFixed(1), py.toFixed(1)];
    return `M${a},${(py - r).toFixed(1)}L${(px + r).toFixed(1)},${b}L${a},${(py + r).toFixed(1)}L${(px - r).toFixed(1)},${b}Z`;
  }

  /** the record in focus is drawn last, over the others */
  const curves = $derived([...drawn.curves].sort((a, b) => Number(a.id === focus) - Number(b.id === focus)));
  const points = $derived([...drawn.points].sort((a, b) => Number(a.id === focus) - Number(b.id === focus)));
  const dim = (id: string) => (focus && id !== focus ? 0.22 : 1);

  // ---- the pointer: the nearest point answers; a drag zooms; a double click goes back ----

  let hovered = $state<(Target & { px: number; py: number }) | null>(null);
  let drag = $state<{ x0: number; y0: number; x1: number; y1: number } | null>(null);

  function local(event: PointerEvent | MouseEvent): [number, number] {
    const box = (event.currentTarget as Element).getBoundingClientRect();
    return [event.clientX - box.left, event.clientY - box.top];
  }
  function find(px: number, py: number) {
    const placed = drawn.targets.map((t) => ({ ...t, px: x(t.x), py: y(t.y) }));
    return nearest(placed.filter((t) => Number.isFinite(t.py)), px, py);
  }
  function down(event: PointerEvent) {
    if (event.button !== 0) return;
    const [px, py] = local(event);
    drag = { x0: px, y0: py, x1: px, y1: py };
    (event.currentTarget as Element).setPointerCapture(event.pointerId);
  }
  function move(event: PointerEvent) {
    const [px, py] = local(event);
    if (drag) {
      drag = { ...drag, x1: px, y1: py };
      hovered = null;
      return;
    }
    hovered = find(px, py);
  }
  function up(event: PointerEvent) {
    if (!drag) return;
    const { x0, y0, x1, y1 } = drag;
    drag = null;
    if (Math.abs(x1 - x0) > 8 && Math.abs(y1 - y0) > 8) {
      const xs = [x.invert(Math.min(x0, x1)), x.invert(Math.max(x0, x1))] as [number, number];
      const ys = [y.invert(Math.max(y0, y1)), y.invert(Math.min(y0, y1))] as [number, number];
      zoom = { meaning, domain: { x: xs, y: ys } };
      return;
    }
    const [px, py] = local(event);
    const target = find(px, py);
    if (target?.id) onselect?.(target.id);
  }

  // ---- the figure as an image ----

  /** The plot as a PNG file, with the colours of the theme written into it */
  async function download() {
    if (!svg) return;
    const copy = svg.cloneNode(true) as SVGSVGElement;
    const from = [svg, ...svg.querySelectorAll('*')];
    const to = [copy, ...copy.querySelectorAll('*')];
    const kept = ['fill', 'stroke', 'stroke-width', 'stroke-dasharray', 'opacity', 'fill-opacity', 'font-family', 'font-size', 'font-weight'];
    from.forEach((element, k) => {
      const style = getComputedStyle(element);
      const copied = to[k]!;
      for (const name of kept) copied.setAttribute(name, style.getPropertyValue(name));
      // inline styles name CSS variables, which the image does not have: they would
      // override the colours just written
      copied.removeAttribute('style');
    });
    copy.querySelector('.catch')?.remove();
    copy.setAttribute('xmlns', 'http://www.w3.org/2000/svg');
    const page = getComputedStyle(document.documentElement).getPropertyValue('--page').trim();
    const image = new Image();
    image.src = `data:image/svg+xml;charset=utf-8,${encodeURIComponent(new XMLSerializer().serializeToString(copy))}`;
    await image.decode();
    const canvas = document.createElement('canvas');
    [canvas.width, canvas.height] = [width * 2, height * 2];
    const context = canvas.getContext('2d')!;
    context.fillStyle = page || '#ffffff';
    context.fillRect(0, 0, canvas.width, canvas.height);
    context.drawImage(image, 0, 0, canvas.width, canvas.height);
    const link = document.createElement('a');
    link.download = `htm-${property.id}.png`;
    link.href = canvas.toDataURL('image/png');
    link.click();
  }

  onMount(() => {
    mounted = true;
    const motion = matchMedia('(prefers-reduced-motion: reduce)');
    still = motion.matches;
    const changed = () => (still = motion.matches);
    motion.addEventListener('change', changed);
    return () => motion.removeEventListener('change', changed);
  });

  const symbol = $derived(property.symbol);
</script>

<div class="tools">
  <span class="quiet">Drag to zoom{zoomed ? ', double-click to go back' : ''}</span>
  {#if zoomed}<button class="link" type="button" onclick={() => (zoom = null)}><ZoomOut />Show everything</button>{/if}
  <button class="link" type="button" onclick={download}><ImageDown />Download image</button>
</div>
<div
  class="plot"
  bind:clientWidth={width}
  bind:clientHeight={height}
  role="img"
  aria-label="{property.label} against temperature{table ? '. The table below lists the same records.' : ''}"
>
  {#if width && height}
    <svg bind:this={svg} {width} {height} aria-hidden="true" font-family="var(--font)">
      <defs>
        <clipPath id="plot-area-{uid}"><rect width={plotWidth} height={plotHeight} /></clipPath>
      </defs>
      <g transform="translate({MARGIN.left},{MARGIN.top})">
        <!-- the axes: hairlines at the ticks, the lines of the axes, their names -->
        {#each yTicks as t (t.value)}
          <line class="grid" x1="0" x2={plotWidth} y1={y(t.value)} y2={y(t.value)} />
          <text class="tick" x="-8" y={y(t.value)} dy="0.32em" text-anchor="end">
            {t.mantissa ? `${t.mantissa}×` : ''}10<tspan dy="-0.55em" font-size="10">{String(t.exponent).replace('-', '−')}</tspan>
          </text>
        {/each}
        {#each xTicks as t (t)}
          <line class="grid" x1={x(t)} x2={x(t)} y1="0" y2={plotHeight} />
          <text class="tick" x={x(t)} y={plotHeight + 18} text-anchor="middle">{xFormat(t)}</text>
        {/each}
        <line class="axis" x1="0" x2={plotWidth} y1={plotHeight} y2={plotHeight} />
        <line class="axis" x1="0" x2="0" y1="0" y2={plotHeight} />
        <text class="title" x={plotWidth / 2} y={plotHeight + 44} text-anchor="middle">
          {inverse ? '1000 / T (K⁻¹)' : 'Temperature (K)'}
        </text>
        <text class="title" transform="translate({-64},{plotHeight / 2}) rotate(-90)" text-anchor="middle">
          {symbol}{#if property.subscript}<tspan baseline-shift="sub" font-size="11">{property.subscript}</tspan>{/if} ({unit})
        </text>

        <g clip-path="url(#plot-area-{uid})">
          <!-- under the curves: the spread of the selection and the band of the record in focus -->
          <g class="fills">
            {#each drawn.spread as piece, k (k)}
              <path d={area(piece.area)} style:fill="var(--ink)" fill-opacity="0.09" />
            {/each}
            {#if drawn.band}
              {#key drawn.band.id}
                <path d={area(drawn.band)} style:fill={drawn.band.colour} fill-opacity="0.2" transition:fade={{ duration: fading }} />
              {/key}
            {/if}
          </g>
          {#each drawn.spread as piece, k (k)}
            <path class="edge" d={line(piece.low.x, piece.low.y)} />
            <path class="edge" d={line(piece.high.x, piece.high.y)} />
          {/each}

          {#each curves as c (c.id)}
            {@const inFocus = c.id === focus}
            <g class="curve" style:opacity={dim(c.id)} transition:fade={{ duration: fading }}>
              {#if c.single}
                {@const px = x(c.x[0]!)}
                {@const py = y(c.y[0]!)}
                {#if c.bar}
                  <line x1={px} x2={px} y1={y(c.bar[0])} y2={y(c.bar[1])} style:stroke={c.colour} stroke-width="1.2" />
                {/if}
                <path d={diamond(px, py, inFocus ? 7 : 5.5)} style:fill={c.colour} />
              {:else}
                <path
                  d={line(c.x, c.y)}
                  fill="none"
                  style:stroke={c.colour}
                  stroke-width={inFocus ? 3.5 : 2}
                  stroke-dasharray={c.dash}
                  stroke-linecap="round"
                  stroke-linejoin="round"
                />
              {/if}
            </g>
          {/each}

          {#each points as p (p.id)}
            {@const inFocus = p.id === focus}
            <g class="points" style:opacity={dim(p.id)} transition:fade={{ duration: fading }}>
              {#each p.x as xv, k (k)}
                {@const px = x(xv)}
                {@const low = p.low[k] ?? null}
                {@const high = p.high[k] ?? null}
                {#if low !== null || high !== null}
                  {@const top = y(high ?? p.y[k]!)}
                  {@const bottom = low !== null && low > 0 ? y(low) : plotHeight}
                  <line x1={px} x2={px} y1={top} y2={bottom} style:stroke={p.colour} stroke-width="1.2" />
                  {#if high !== null}<line x1={px - 3} x2={px + 3} y1={top} y2={top} style:stroke={p.colour} stroke-width="1.2" />{/if}
                  {#if low !== null && low > 0}<line x1={px - 3} x2={px + 3} y1={bottom} y2={bottom} style:stroke={p.colour} stroke-width="1.2" />{/if}
                {/if}
                <circle cx={px} cy={y(p.y[k]!)} r={inFocus ? 4 : 3} style:fill="var(--page)" style:stroke={p.colour} stroke-width="1.5" />
              {/each}
            </g>
          {/each}

          {#if drawn.mean}
            <path
              class="curve mean"
              d={line(drawn.mean.x, drawn.mean.y)}
              fill="none"
              style:stroke="var(--ink)"
              stroke-width="3"
              stroke-dasharray="9 3 3 3"
              transition:fade={{ duration: fading }}
            />
          {/if}

          {#each drawn.own as o (o.id)}
            <g class="own" transition:fade={{ duration: fading }}>
              {#if o.fit}<path class="own-fit" class:given={o.given} d={line(o.fit.x, o.fit.y)} transition:fade={{ duration: fading }} />{/if}
              {#each o.x as xv, k (k)}
                <path class="marker" transform="translate({x(xv)},{y(o.y[k]!)})" d={MARKER_PATHS[o.marker]} />
              {/each}
            </g>
          {/each}

          {#if hovered}
            <circle class="ring" cx={hovered.px} cy={hovered.py} r="6" />
          {/if}
          {#if drag}
            <rect
              class="zoom"
              x={Math.min(drag.x0, drag.x1)}
              y={Math.min(drag.y0, drag.y1)}
              width={Math.abs(drag.x1 - drag.x0)}
              height={Math.abs(drag.y1 - drag.y0)}
            />
          {/if}
        </g>

        <!-- svelte-ignore a11y_no_static_element_interactions (the pointer adds labels and opens records: the table below does both) -->
        <rect
          class="catch"
          class:pointing={hovered?.id}
          width={plotWidth}
          height={plotHeight}
          onpointerdown={down}
          onpointermove={move}
          onpointerup={up}
          onpointerleave={() => !drag && (hovered = null)}
          ondblclick={() => (zoom = null)}
        />
      </g>
    </svg>
  {/if}
  {#if hovered}
    {@const left = MARGIN.left + hovered.px}
    <div
      class="tip"
      style:left="{Math.min(left + 14, width - 300)}px"
      style:top="{Math.max(0, Math.min(MARGIN.top + hovered.py + 14, height - 110))}px"
    >
      <b>{hovered.hover.title}</b>
      {#each hovered.hover.lines as l, k (k)}<div>{l}</div>{/each}
    </div>
  {/if}
</div>

<style>
  .plot {
    position: relative;
    width: 100%;
    height: clamp(340px, 56vh, 620px);
  }
  svg {
    display: block;
    font-size: 13px;
    user-select: none;
  }
  .tools {
    display: flex;
    flex-wrap: wrap;
    justify-content: flex-end;
    gap: 4px 16px;
    margin-top: 6px;
    font-size: 14px;
  }
  .grid {
    stroke: var(--rule-2);
    shape-rendering: crispEdges;
  }
  .axis {
    stroke: var(--ink-2);
    shape-rendering: crispEdges;
  }
  .tick {
    fill: var(--ink-2);
    font-variant-numeric: tabular-nums;
  }
  .title {
    fill: var(--ink);
    font-size: 14px;
  }
  .edge {
    fill: none;
    stroke: var(--ink-2);
    stroke-width: 1;
  }
  .curve,
  .own .own-fit {
    fill: none;
    stroke: var(--ink);
    stroke-width: 1.5;
  }
  .own .own-fit:not(.given) {
    stroke-dasharray: 6 3;
  }
  .own .own-fit.given {
    stroke-width: 2.5;
  }
  .own .marker {
    fill: var(--page);
    stroke: var(--ink);
    stroke-width: 2;
    stroke-linejoin: round;
  }
  .points {
    transition: opacity 0.15s;
  }
  .ring {
    fill: none;
    stroke: var(--ink);
    stroke-width: 1.5;
    pointer-events: none;
  }
  .zoom {
    fill: var(--accent);
    fill-opacity: 0.08;
    stroke: var(--accent);
    stroke-width: 1;
  }
  .catch {
    fill: transparent;
    cursor: crosshair;
  }
  .catch.pointing {
    cursor: pointer;
  }
  .tip {
    position: absolute;
    z-index: 5;
    max-width: 300px;
    padding: 6px 10px;
    border: 1px solid var(--rule);
    border-radius: 4px;
    background: var(--raised);
    box-shadow: 0 4px 14px rgb(0 0 0 / 0.12);
    font-size: 14px;
    line-height: 1.4;
    pointer-events: none;
  }
</style>
