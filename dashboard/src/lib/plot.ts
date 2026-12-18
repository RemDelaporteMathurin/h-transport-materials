// What the plot of the explorer draws, in the units of the data: the component
// (components/Plot.svelte) only places it with the scales of D3. Nothing here
// computes a value of the database: the curves are the laws of the records,
// evaluated as the Python package does (arrhenius.ts).
import { bandFactors, curve, fit, type Mean, type Spread } from './arrhenius.ts';
import { DASHES, GREY } from './colours.ts';
import type { Entry } from './data/entries.ts';
import type { Dataset } from './overlay.ts';
import { energy, meaning, number } from './format.ts';

/** stroke-dasharray of each line style, in pixels */
export const DASH_ARRAYS = { solid: '', dash: '8 5', dot: '2 3' } as const;

/** A text shown when the pointer is near a point: a title and lines */
export interface Hover {
  title: string;
  lines: string[];
}
/** A place that answers the pointer, in the units of the plot (x as drawn: T or 1000/T) */
export interface Target {
  x: number;
  y: number;
  hover: Hover;
  /** the record it belongs to, chosen by a click */
  id?: string;
}

export interface Curve {
  id: string;
  colour: string;
  dash: string;
  /** a single value is a diamond rather than a line */
  single: boolean;
  x: number[];
  y: number[];
  /** printed uncertainty of a single value: low and high */
  bar: [number, number] | null;
}
export interface Points {
  id: string;
  colour: string;
  x: number[];
  y: number[];
  /** ends of the error bars; null where the paper gives none */
  low: (number | null)[];
  high: (number | null)[];
}
/** A closed shape: the band of a record, or the spread of the selection */
export interface Area {
  x: number[];
  y: number[];
}
/** A reader's own points: one marker shape per dataset, in the colour of the text */
export interface Own {
  id: string;
  name: string;
  /** index of the marker: cross, plus, square, triangle, then again */
  marker: number;
  x: number[];
  y: number[];
  /** the curve is a law typed rather than a fit of the points */
  given?: boolean;
  /** the Arrhenius law fitted to the points, when asked and possible */
  fit: Area | null;
}
/** The marker of each dataset, centred on the point: cross, plus, square, triangle */
export const MARKER_PATHS = ['M-4.5 -4.5L4.5 4.5M-4.5 4.5L4.5 -4.5', 'M-6 0H6M0 -6V6', 'M-4 -4H4V4H-4Z', 'M0 -5.5L5 4H-5Z'];
export const MARKERS = MARKER_PATHS.length;
export interface Layers {
  /** pieces of the spread: the shape and its two edges */
  spread: { area: Area; low: Area; high: Area }[];
  /** the band of the record in focus, or of the only record */
  band: (Area & { id: string; colour: string }) | null;
  curves: Curve[];
  points: Points[];
  mean: Area | null;
  own: Own[];
  targets: Target[];
}

/** Everything drawn, in drawing order. Curves are listed by record, whatever the focus. */
export function layers(
  entries: Entry[],
  colours: Map<string, string>,
  options: {
    inverse: boolean;
    showPoints: boolean;
    focus: string | null;
    mean: Mean | null;
    spread: Spread[][];
    unit: string;
    own?: Dataset[];
    /** draw the Arrhenius law fitted to each dataset */
    ownFit?: boolean;
  }
): Layers {
  const { inverse, showPoints, focus, unit } = options;
  const x = (T: number) => (inverse ? 1000 / T : T);
  const out: Layers = { spread: [], band: null, curves: [], points: [], mean: null, own: [], targets: [] };

  for (const piece of options.spread) {
    const xs = piece.map((s) => x(s.T));
    const low = piece.map((s) => s.mean / s.factor);
    const high = piece.map((s) => s.mean * s.factor);
    out.spread.push({
      area: { x: [...xs, ...xs.toReversed()], y: [...low, ...high.toReversed()] },
      low: { x: xs, y: low },
      high: { x: xs, y: high }
    });
    for (const [k, s] of piece.entries()) {
      const hover = {
        title: `Spread of ${s.n} records`,
        lines: [`${Math.round(s.T)} K: ${number(s.mean / s.factor)} to ${number(s.mean * s.factor)} ${unit}`, `within a factor ${number(s.factor)} of their mean`]
      };
      out.targets.push({ x: xs[k]!, y: low[k]!, hover }, { x: xs[k]!, y: high[k]!, hover });
    }
  }

  for (const e of entries) {
    const colour = colours.get(e.id) ?? GREY;
    const c = curve(e, e.range ?? [300, 1000]);
    const name = `${e.material}, ${e.record.isotope}`;
    const at = (T: number, y: number | undefined, how = '') => ({
      title: e.label,
      lines: [name, `${how}${Math.round(T)} K: ${number(y ?? NaN)} ${unit}`]
    });
    const n = e.record.normalized;
    const own = n.selected === 'constant' ? n.uncertainty?.value : undefined;
    out.curves.push({
      id: e.id,
      colour,
      dash: DASH_ARRAYS[DASHES[e.record.isotope]],
      single: c.T.length === 1,
      x: c.T.map(x),
      y: c.y,
      bar: own ? [own.low, own.high] : null
    });
    for (const [k, T] of c.T.entries()) out.targets.push({ x: x(T), y: c.y[k]!, hover: at(T, c.y[k]), id: e.id });

    // one band at a time: the bands of a whole selection would hide each other
    const { band } = e;
    if (band && c.T.length > 1 && (e.id === focus || entries.length === 1)) {
      const ends = c.T.map((T, k) => bandFactors(band, T).map((f) => f * (c.y[k] ?? NaN)));
      out.band = {
        id: e.id,
        colour,
        x: [...c.T, ...c.T.toReversed()].map(x),
        y: [...ends.map(([low]) => low!), ...ends.map(([, high]) => high!).toReversed()]
      };
    }

    if (showPoints && e.points) {
      const { T, y, errors } = e.points;
      out.points.push({
        id: e.id,
        colour,
        x: T.map(x),
        y,
        low: y.map((_, k) => errors?.low[k] ?? null),
        high: y.map((_, k) => errors?.high[k] ?? null)
      });
      for (const [k, t] of T.entries()) {
        const hover = at(t, y[k], 'measured at ');
        const [low, high] = [errors?.low[k] ?? null, errors?.high[k] ?? null];
        if (errors && (low !== null || high !== null)) {
          const text = low === null ? `up to ${number(high!)}` : high === null ? `down to ${number(low)}` : `${number(low)} to ${number(high)}`;
          hover.lines.push(`error bar: ${text} (${meaning(errors.meaning)})`);
        }
        out.targets.push({ x: x(t), y: y[k]!, hover, id: e.id });
      }
    }
  }

  for (const [k, d] of (options.own ?? []).entries()) {
    const fitted = d.given ? null : options.ownFit ? fit(d.T, d.y) : null;
    const law = d.given ?? fitted;
    const c = law ? curve(law, law.range) : null;
    out.own.push({
      id: d.id,
      name: d.name,
      marker: k % MARKERS,
      x: d.T.map(x),
      y: d.y,
      fit: c ? { x: c.T.map(x), y: c.y } : null,
      given: Boolean(d.given)
    });
    if (law && c) {
      const lines = [`${number(law.preExp)} ${unit}, ${energy(law.energy)} eV` + (fitted ? `, from ${fitted.n} points` : '')];
      for (const [i, T] of c.T.entries()) {
        out.targets.push({
          x: x(T),
          y: c.y[i]!,
          hover: { title: fitted ? `Arrhenius fit of ${d.name}` : d.name, lines: [...lines, `${Math.round(T)} K: ${number(c.y[i]!)} ${unit}`] }
        });
      }
    }
    for (const [i, T] of d.T.entries()) {
      out.targets.push({ x: x(T), y: d.y[i]!, hover: { title: d.name, lines: ['Your data', `${Math.round(T)} K: ${number(d.y[i]!)} ${unit}`] } });
    }
  }

  const { mean } = options;
  if (mean) {
    const c = curve(mean, mean.range);
    out.mean = { x: c.T.map(x), y: c.y };
    for (const [k, T] of c.T.entries()) {
      out.targets.push({ x: x(T), y: c.y[k]!, hover: { title: `Mean of ${mean.n} records`, lines: [`${Math.round(T)} K: ${number(c.y[k] ?? NaN)} ${unit}`] } });
    }
  }
  return out;
}

export type Domain = { x: [number, number]; y: [number, number] };

/** What the axes cover when the reader has not zoomed: everything drawn, with a
 * margin. The values axis is logarithmic, so its margin is a factor. */
export function extent(l: Layers): Domain | null {
  const xs: number[] = [];
  const ys: number[] = [];
  const add = (x: number[], y: (number | null)[]) => {
    xs.push(...x);
    for (const v of y) if (v !== null && v > 0 && Number.isFinite(v)) ys.push(v);
  };
  for (const s of l.spread) add(s.area.x, s.area.y);
  if (l.band) add(l.band.x, l.band.y);
  for (const c of l.curves) add(c.x, [...c.y, ...(c.bar ?? [])]);
  for (const p of l.points) add(p.x, [...p.y, ...p.low, ...p.high]);
  if (l.mean) add(l.mean.x, l.mean.y);
  for (const o of l.own) {
    add(o.x, o.y);
    if (o.fit) add(o.fit.x, o.fit.y);
  }
  const finite = xs.filter(Number.isFinite);
  if (!finite.length || !ys.length) return null;
  let [x0, x1] = [Math.min(...finite), Math.max(...finite)];
  let [y0, y1] = [Math.log10(Math.min(...ys)), Math.log10(Math.max(...ys))];
  // a single temperature or a single value still has a width
  if (x1 - x0 < 1e-9) [x0, x1] = [x0 * 0.9, x1 * 1.1];
  if (y1 - y0 < 1e-9) [y0, y1] = [y0 - 0.5, y1 + 0.5];
  const [dx, dy] = [(x1 - x0) * 0.03, (y1 - y0) * 0.05];
  return { x: [x0 - dx, x1 + dx], y: [10 ** (y0 - dy), 10 ** (y1 + dy)] };
}

const SUPERSCRIPT: { [c: string]: string } = { '-': '⁻', '0': '⁰', '1': '¹', '2': '²', '3': '³', '4': '⁴', '5': '⁵', '6': '⁶', '7': '⁷', '8': '⁸', '9': '⁹' };
/** 10⁻⁷ */
export const power = (e: number) => `10${[...String(e)].map((c) => SUPERSCRIPT[c]).join('')}`;

/** Ticks of the logarithmic axis: the powers of ten when it covers three of them or
 * more; otherwise also 2 and 5 times them, or every multiple within one decade */
export interface LogTick {
  value: number;
  /** as text: 2×10⁻⁸ */
  label: string;
  /** to draw it with a raised exponent: 2 and -8, or null and -8 for 10⁻⁸ */
  mantissa: number | null;
  exponent: number;
}
export function logTicks([low, high]: [number, number]): LogTick[] {
  const [a, b] = [Math.floor(Math.log10(low)), Math.ceil(Math.log10(high))];
  const decades = Math.log10(high) - Math.log10(low);
  const out: LogTick[] = [];
  // at most about eight labels
  const every = Math.max(1, Math.ceil((b - a) / 8));
  for (let e = a; e <= b; e++) {
    if (decades >= 3) {
      if ((e - a) % every === 0) out.push({ value: 10 ** e, label: power(e), mantissa: null, exponent: e });
      continue;
    }
    for (const m of decades >= 0.7 ? [1, 2, 5] : [1, 2, 3, 4, 5, 6, 7, 8, 9]) {
      const value = m * 10 ** e;
      out.push({ value, label: m === 1 ? power(e) : `${m}×${power(e)}`, mantissa: m === 1 ? null : m, exponent: e });
    }
  }
  return out.filter((t) => t.value >= low * (1 - 1e-9) && t.value <= high * (1 + 1e-9));
}

/** The nearest target to a point, in pixels, within reach */
export function nearest<T extends { px: number; py: number }>(targets: T[], x: number, y: number, reach = 24): T | null {
  let best: T | null = null;
  let distance = reach * reach;
  for (const t of targets) {
    const d = (t.px - x) ** 2 + (t.py - y) ** 2;
    if (d <= distance) [best, distance] = [t, d];
  }
  return best;
}
