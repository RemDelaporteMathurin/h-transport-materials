<script lang="ts">
  import { onMount } from 'svelte';
  import type { Data, Layout, PlotlyHTMLElement } from 'plotly.js';
  import { bandFactors, curve, type Mean, type Spread } from '#lib/arrhenius.ts';
  import { DASHES, GREY } from '#lib/colours.ts';
  import type { Entry } from '#lib/data/entries.ts';
  import type { PropertyInfo } from '#lib/data/types.ts';
  import { meaning, number } from '#lib/format.ts';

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
  }
  let { entries, property, unit, colours, mean, spread = [], inverse, showPoints, focus, onselect, table = true }: Props = $props();

  let element: HTMLDivElement;
  let Plotly = $state.raw<typeof import('plotly.js') | null>(null);
  let failed = $state(false);
  // changes with the theme, so that the colours read from the page follow
  let theme = $state(0);

  onMount(() => {
    import('plotly.js-basic-dist-min').then(
      (module) => (Plotly = module.default),
      () => (failed = true)
    );
    const changed = () => theme++;
    const system = matchMedia('(prefers-color-scheme: dark)');
    system.addEventListener('change', changed);
    const observer = new MutationObserver(changed);
    observer.observe(document.documentElement, { attributeFilter: ['data-theme'] });
    // Plotly only follows the window: the plot also narrows when a record opens
    const resize = new ResizeObserver(() => {
      if (Plotly && (element as Partial<PlotlyHTMLElement>).on) void Plotly.Plots.resize(element);
    });
    resize.observe(element);
    return () => {
      resize.disconnect();
      system.removeEventListener('change', changed);
      observer.disconnect();
      Plotly?.purge(element);
    };
  });

  /** A colour of the theme (#rrggbb), see-through: plotly does not fade the fills */
  function faded(colour: string, alpha: number): string {
    const [r, g, b] = [1, 3, 5].map((k) => parseInt(colour.slice(k, k + 2), 16));
    return `rgba(${r}, ${g}, ${b}, ${alpha})`;
  }

  function traces(css: (name: string) => string): Data[] {
    const x = (T: number) => (inverse ? 1000 / T : T);
    const out: Data[] = [];
    // under everything else: the spread is the background of the curves
    for (const piece of spread) {
      const edge = (side: 1 | -1, fill: Partial<Data>) =>
        out.push({
          type: 'scatter',
          mode: 'lines',
          x: piece.map((s) => x(s.T)),
          y: piece.map((s) => s.mean * s.factor ** side),
          line: { color: css('--ink-2'), width: 1 },
          hovertemplate: piece.map(
            (s) =>
              `<b>Spread of ${s.n} records</b><br>${Math.round(s.T)} K: ${number(s.mean / s.factor)} to ${number(s.mean * s.factor)} ${unit}<br>within a factor ${number(s.factor)} of their mean<extra></extra>`
          ),
          ...fill
        } as Data);
      edge(-1, {});
      edge(1, { fill: 'tonexty', fillcolor: faded(css('--ink'), 0.09) });
    }
    // the record in focus is drawn last, over the others
    const ordered = [...entries].sort((a, b) => Number(a.id === focus) - Number(b.id === focus));
    for (const e of ordered) {
      const colour = css((colours.get(e.id) ?? GREY).slice(4, -1)) // var(--name) -> --name;
      const inFocus = e.id === focus;
      const opacity = focus && !inFocus ? 0.22 : 1;
      const name = `<b>${e.label}</b><br>${e.material}, ${e.record.isotope}`;
      const hover = (T: number, y: number | undefined, how = '') =>
        `${name}<br>${how}${Math.round(T)} K: ${number(y ?? NaN)} ${unit}<extra></extra>`;
      const c = curve(e, e.range ?? [300, 1000]);
      const { band } = e;
      // one at a time: the bands of a whole selection would hide each other
      if (band && c.T.length > 1 && (inFocus || entries.length === 1)) {
        const ends = c.T.map((T, k) => bandFactors(band, T).map((f) => f * (c.y[k] ?? NaN)));
        out.push({
          type: 'scatter',
          mode: 'lines',
          x: [...c.T, ...c.T.toReversed()].map(x),
          y: [...ends.map(([low]) => low!), ...ends.map(([, high]) => high!).toReversed()],
          line: { width: 0 },
          fill: 'toself',
          fillcolor: faded(colour, 0.2),
          hoverinfo: 'skip'
        });
      }
      const own = e.record.normalized.selected === 'constant' ? e.record.normalized.uncertainty?.value : undefined;
      out.push({
        type: 'scatter',
        mode: c.T.length > 1 ? 'lines' : 'markers',
        x: c.T.map(x),
        y: c.y,
        line: { color: colour, width: inFocus ? 3.5 : 2, dash: DASHES[e.record.isotope] },
        marker: { color: colour, size: inFocus ? 11 : 9, symbol: 'diamond' },
        ...(own && { error_y: bars(c.y, [own.low], [own.high], colour) }),
        opacity,
        hovertemplate: c.T.map((T, k) => hover(T, c.y[k])),
        customdata: c.T.map(() => e.id)
      });
      if (showPoints && e.points) {
        const { T, y, errors } = e.points;
        const bar = (k: number) => {
          const [low, high] = [errors?.low[k] ?? null, errors?.high[k] ?? null];
          if (!errors || (low === null && high === null)) return '';
          const text =
            low === null ? `up to ${number(high!)}` : high === null ? `down to ${number(low)}` : `${number(low)} to ${number(high)}`;
          return `<br>error bar: ${text} (${meaning(errors.meaning)})<extra></extra>`;
        };
        out.push({
          type: 'scatter',
          mode: 'markers',
          x: T.map(x),
          y,
          marker: { color: css('--page'), size: inFocus ? 8 : 6, line: { color: colour, width: 1.5 } },
          ...(errors && { error_y: bars(y, errors.low, errors.high, colour) }),
          opacity,
          hovertemplate: T.map((t, k) => hover(t, y[k], 'measured at ') + bar(k)),
          customdata: T.map(() => e.id)
        });
      }
    }
    if (mean) {
      const c = curve(mean, mean.range);
      const at = (T: number, y: number | undefined) =>
        `<b>Mean of ${mean.n} records</b><br>${Math.round(T)} K: ${number(y ?? NaN)} ${unit}<extra></extra>`;
      out.push({
        type: 'scatter',
        mode: 'lines',
        x: c.T.map(x),
        y: c.y,
        line: { color: css('--ink'), width: 3, dash: 'dashdot' },
        hovertemplate: c.T.map((T, k) => at(T, c.y[k]))
      });
    }
    return out;
  }

  /** Plotly takes lengths. A side without a bar has none, and one that reaches
   * zero goes down to the edge of the plot. */
  function bars(y: number[], low: (number | null)[], high: (number | null)[], color: string) {
    return {
      type: 'data' as const,
      symmetric: false,
      array: y.map((v, k) => (high[k] ?? v) - v),
      arrayminus: y.map((v, k) => v - (low[k] ?? v)),
      color,
      thickness: 1.2,
      width: 3
    };
  }

  $effect(() => {
    if (!Plotly) return;
    void theme;
    const style = getComputedStyle(document.documentElement);
    const css = (name: string) => style.getPropertyValue(name).trim();
    const axis = {
      gridcolor: css('--rule-2'),
      linecolor: css('--ink-2'),
      tickcolor: css('--ink-2'),
      ticks: 'outside' as const,
      showline: true,
      zeroline: false
    };
    const symbol = property.subscript ? `${property.symbol}<sub>${property.subscript}</sub>` : property.symbol;
    const layout: Partial<Layout> = {
      margin: { l: 76, r: 16, t: 12, b: 52 },
      paper_bgcolor: 'rgba(0,0,0,0)',
      plot_bgcolor: 'rgba(0,0,0,0)',
      font: { family: css('--font'), color: css('--ink'), size: 14 },
      xaxis: { ...axis, title: { text: inverse ? '1000 / T (K⁻¹)' : 'Temperature (K)' } },
      yaxis: { ...axis, type: 'log', exponentformat: 'power', title: { text: `${symbol} (${unit})`, standoff: 14 }, automargin: true },
      hoverlabel: {
        bgcolor: css('--raised'),
        bordercolor: css('--rule'),
        font: { family: css('--font'), color: css('--ink'), size: 14 },
        align: 'left'
      },
      modebar: { bgcolor: 'rgba(0,0,0,0)', color: css('--ink-2'), activecolor: css('--accent') },
      hovermode: 'closest',
      showlegend: false,
      // keeps the zoom as long as the axes mean the same
      uirevision: `${property.id} ${unit} ${inverse}`
    };
    const plot = element as unknown as PlotlyHTMLElement;
    const first = !plot.on;
    void Plotly.react(element, traces(css), layout, {
      displaylogo: false,
      modeBarButtonsToRemove: ['lasso2d', 'select2d', 'autoScale2d']
    });
    if (first) {
      plot.on('plotly_click', (event) => {
        const id = event.points[0]?.customdata;
        if (typeof id === 'string') onselect?.(id);
      });
    }
  });
</script>

{#if failed}<p class="quiet">The plot could not be loaded.{table ? ' The table below lists the same records.' : ''}</p>{/if}
<div
  class="plot"
  bind:this={element}
  role="img"
  aria-label="{property.label} against temperature{table ? '. The table below lists the same records.' : ''}"
></div>

<style>
  .plot {
    width: 100%;
    height: clamp(340px, 56vh, 620px);
  }
</style>
