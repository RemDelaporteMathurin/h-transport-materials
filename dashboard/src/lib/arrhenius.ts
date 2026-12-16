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
