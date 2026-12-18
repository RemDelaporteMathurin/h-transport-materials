/** eV/K, CODATA: the value the Python package uses */
export const K_B = 8.617333262e-5;

export interface Law {
  preExp: number;
  energy: number;
}

export function valueAt(law: Law, T: number): number {
  return law.preExp * Math.exp(-law.energy / (K_B * T));
}

/** The law over its range, in n temperatures equally spaced in 1/T, so that
 * the curve is as smooth at low temperature as at high temperature */
export function curve(law: Law, range: [number, number], n = 60): { T: number[]; y: number[] } {
  const [low, high] = range;
  if (low === high) return { T: [low], y: [valueAt(law, low)] };
  const T = Array.from({ length: n }, (_, k) => 1 / (1 / low + (k / (n - 1)) * (1 / high - 1 / low)));
  T[0] = low;
  T[n - 1] = high;
  return { T, y: T.map((t) => valueAt(law, t)) };
}

export interface Fit extends Law {
  range: [number, number];
  /** points fitted */
  n: number;
}

/** Arrhenius law fitted to points, as HTM fits the points of a record
 * (transforms.fit_arrhenius): unweighted least squares on ln(y) against 1/T.
 * Needs two temperatures at least. */
export function fit(T: number[], y: number[]): Fit | null {
  const n = Math.min(T.length, y.length);
  if (n < 2 || new Set(T.slice(0, n)).size < 2) return null;
  const xs = T.slice(0, n).map((t) => 1 / t);
  const ls = y.slice(0, n).map(Math.log);
  const mx = xs.reduce((a, b) => a + b, 0) / n;
  const ml = ls.reduce((a, b) => a + b, 0) / n;
  let sxy = 0;
  let sxx = 0;
  for (let k = 0; k < n; k++) {
    sxy += (xs[k]! - mx) * (ls[k]! - ml);
    sxx += (xs[k]! - mx) ** 2;
  }
  const slope = sxy / sxx;
  return { preExp: Math.exp(ml - slope * mx), energy: -slope * K_B, range: [Math.min(...T), Math.max(...T)], n };
}

export interface Mean extends Law {
  range: [number, number];
  /** number of laws */
  n: number;
}

/** Mean law, as PropertiesGroup.mean of the Python package: geometric mean of
 * the pre-exponential factors and arithmetic mean of the energies. Drawn from
 * the lowest to the highest temperature of the records. */
export function mean(laws: (Law & { range: [number, number] | null })[]): Mean | null {
  const n = laws.length;
  if (n < 2) return null;
  const ranges = laws.flatMap((l) => (l.range ? [l.range] : []));
  return {
    n,
    preExp: Math.exp(laws.reduce((sum, l) => sum + Math.log(l.preExp), 0) / n),
    energy: laws.reduce((sum, l) => sum + l.energy, 0) / n,
    range: ranges.length ? [Math.min(...ranges.map((r) => r[0])), Math.max(...ranges.map((r) => r[1]))] : [300, 1000]
  };
}

/** What is known of the uncertainty of a law: HTM's fit of data points, or an
 * uncertainty the paper gives on the whole law (factors on its value) */
export type Band =
  | {
      from: 'fit';
      /** points fitted */
      n: number;
      /** standard error of ln(preExp) */
      lnPreExp: number;
      /** standard error of the energy, eV */
      energy: number;
      /** of ln(preExp) and the energy */
      correlation: number;
      /** Student's t for a 95% interval */
      t95: number;
    }
  | { from: 'paper'; low: number; high: number; meaning: string };

/** Factors on the value of a law at the two ends of its band, as
 * ArrheniusProperty.band of the Python package */
export function bandFactors(band: Band, T: number): [number, number] {
  if (band.from === 'paper') return [band.low, band.high];
  const a = band.lnPreExp;
  const b = band.energy / (K_B * T);
  // rounding can make it slightly negative when the points are on the line
  const variance = Math.max(0, a * a + b * b - 2 * band.correlation * a * b);
  const factor = Math.exp(band.t95 * Math.sqrt(variance));
  return [1 / factor, factor];
}

export interface Spread {
  T: number;
  /** geometric mean of the values */
  mean: number;
  /** geometric standard deviation: the spread goes from mean / factor to mean x factor */
  factor: number;
  /** number of laws that cover the temperature */
  n: number;
}

/** Below this number of laws, their spread is not given */
export const MIN_SPREAD = 3;

/** How much the laws disagree at a temperature, as PropertiesGroup.spread of
 * the Python package. Only those whose range covers it count: unlike in the
 * mean law, none is extrapolated. */
export function spreadAt(laws: (Law & { range: [number, number] | null })[], T: number): Spread | null {
  const ln = laws
    .filter((l) => l.range && l.range[0] <= T && T <= l.range[1])
    .map((l) => Math.log(l.preExp) - l.energy / (K_B * T));
  const n = ln.length;
  if (n < MIN_SPREAD) return null;
  const mean = ln.reduce((sum, v) => sum + v, 0) / n;
  const variance = ln.reduce((sum, v) => sum + (v - mean) ** 2, 0) / (n - 1);
  return { T, mean: Math.exp(mean), factor: Math.exp(Math.sqrt(variance)), n };
}

/** The spread over all the temperatures of the laws, in pieces: it stops where
 * fewer than three of them have a value */
export function spread(laws: (Law & { range: [number, number] | null })[], steps = 240): Spread[][] {
  const ranges = laws.flatMap((l) => (l.range ? [l.range] : []));
  if (ranges.length < MIN_SPREAD) return [];
  const { T } = curve({ preExp: 1, energy: 0 }, [Math.min(...ranges.map((r) => r[0])), Math.max(...ranges.map((r) => r[1]))], steps);
  const pieces: Spread[][] = [];
  let piece: Spread[] = [];
  for (const t of T) {
    const at = spreadAt(laws, t);
    if (at) piece.push(at);
    else if (piece.length) {
      pieces.push(piece);
      piece = [];
    }
  }
  if (piece.length) pieces.push(piece);
  return pieces.filter((p) => p.length > 1);
}
