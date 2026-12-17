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

const superscript = (n: string) => [...n].map((c) => SUPERSCRIPT[c] ?? (c === '.' ? '·' : c)).join('');

/** A value as the record holds it, with all its digits */
export function exact(v: number): string {
  const e = v === 0 ? 0 : Math.floor(Math.log10(Math.abs(v)));
  if (e >= -3 && e <= 5) return String(v).replace('-', '−');
  const [mantissa = '', exponent = '0'] = v.toExponential().split('e');
  return `${mantissa.replace('-', '−')} × 10${superscript(exponent.replace('+', ''))}`;
}

/** A unit of a record, written for pint, in print: cm**2 * s**-1 gives cm² s⁻¹ */
export function unit(text: string): string {
  return text
    .replace(/(?:\*\*|\^) ?\(?(-?\d+(?:\.\d+)?)\)?/g, (_, power: string) => superscript(power))
    .replace(/ ?\* ?/g, ' ')
    .replace(/\bdeg_?C\b/g, '°C');
}

/** What an uncertainty is, as the paper says */
const MEANINGS: { [meaning: string]: string } = {
  std: 'standard deviation',
  std_error: 'standard error',
  ci95: '95% confidence interval',
  min_max: 'lowest and highest values',
  instrument: 'accuracy of the instruments',
  not_stated: 'the paper does not say of what kind'
};
/** Releases up to 2026.2 hold an uncertainty without its meaning */
export function meaning(id: string = 'not_stated'): string {
  return MEANINGS[id] ?? id.replaceAll('_', ' ');
}

/** An uncertainty as the paper prints it: ± 0.2 cm² s⁻¹, ± 20%, within a factor 2 */
export function uncertainty(u: { value: number; unit?: string; kind?: string }): string {
  if (u.kind === 'factor') return `within a factor ${exact(u.value)}`;
  if (u.kind === 'relative') return `± ${exact(u.unit === 'percent' ? u.value : Number((100 * u.value).toPrecision(12)))}%`;
  return `± ${exact(u.value)}${u.unit && u.unit !== 'dimensionless' ? ` ${unit(u.unit)}` : ''}`;
}
