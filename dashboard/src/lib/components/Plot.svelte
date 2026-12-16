<script lang="ts">
  import { onMount } from 'svelte';
  import type { Data, Layout, PlotlyHTMLElement } from 'plotly.js';
  import { curve, type Mean } from '#lib/arrhenius.ts';
  import { DASHES, GREY } from '#lib/colours.ts';
  import type { Entry } from '#lib/data/entries.ts';
  import type { PropertyInfo } from '#lib/data/types.ts';
  import { number } from '#lib/format.ts';

  interface Props {
    entries: Entry[];
    property: PropertyInfo;
    unit: string;
    /** record id -> colour, as a CSS variable */
    colours: Map<string, string>;
    mean: Mean | null;
    inverse: boolean;
    showPoints: boolean;
    /** the record drawn in front of the others */
    focus: string | null;
    onselect?: (id: string) => void;
    /** a table of the same records follows */
    table?: boolean;
  }
  let { entries, property, unit, colours, mean, inverse, showPoints, focus, onselect, table = true }: Props = $props();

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

  function traces(css: (name: string) => string): Data[] {
    const x = (T: number) => (inverse ? 1000 / T : T);
    const out: Data[] = [];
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
      out.push({
        type: 'scatter',
        mode: c.T.length > 1 ? 'lines' : 'markers',
        x: c.T.map(x),
        y: c.y,
        line: { color: colour, width: inFocus ? 3.5 : 2, dash: DASHES[e.record.isotope] },
        marker: { color: colour, size: inFocus ? 11 : 9, symbol: 'diamond' },
        opacity,
        hovertemplate: c.T.map((T, k) => hover(T, c.y[k])),
        customdata: c.T.map(() => e.id)
      });
      if (showPoints && e.points) {
        const { T, y } = e.points;
        out.push({
          type: 'scatter',
          mode: 'markers',
          x: T.map(x),
          y,
          marker: { color: css('--page'), size: inFocus ? 8 : 6, line: { color: colour, width: 1.5 } },
          opacity,
          hovertemplate: T.map((t, k) => hover(t, y[k], 'measured at ')),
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
