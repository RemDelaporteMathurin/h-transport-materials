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
