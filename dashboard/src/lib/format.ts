const SUPERSCRIPT: { [c: string]: string } = {
  '-': '⁻', '0': '⁰', '1': '¹', '2': '²', '3': '³', '4': '⁴', '5': '⁵', '6': '⁶', '7': '⁷', '8': '⁸', '9': '⁹'
};

/** Three significant figures: 0.0123, 45.6, 4.10 × 10⁻⁷ */
export function number(v: number): string {
  if (!Number.isFinite(v) || v === 0) return String(v);
  // through toExponential, so that 9.999 gives 10.0 and not 10.00 × 10⁰
  const [mantissa = '', exponent = '0'] = v.toExponential(2).split('e');
  const e = Number(exponent);
  if (e >= -2 && e <= 3) return Number(v.toPrecision(3)).toFixed(Math.max(0, 2 - e));
  return `${mantissa.replace('-', '−')} × 10${[...String(e)].map((c) => SUPERSCRIPT[c]).join('')}`;
}

export function energy(eV: number): string {
  return Math.abs(eV) < 1e-9 ? '0' : eV.toFixed(3).replace('-', '−');
}

export function range(r: [number, number] | null): string {
  if (!r) return 'not given';
  const [low, high] = r.map(Math.round);
  return low === high ? String(low) : `${low}–${high}`;
}

export function capital(text: string): string {
  return text.charAt(0).toUpperCase() + text.slice(1);
}
