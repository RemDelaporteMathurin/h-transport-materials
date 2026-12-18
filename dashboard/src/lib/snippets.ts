// The lines of Python that give a record: with the HTM package, with the
// standard library alone (reading the JSON of the website), and as the
// parameters of FESTIM 2. No value is written in them: each is read from the
// package or from the JSON, so a correction of the record reaches the code.
import type { Entry } from './data/entries.ts';

export type SnippetKind = 'htm' | 'python' | 'festim';

export interface Snippets {
  /** absent when the package's database does not hold the record (added on main) */
  htm?: string;
  python: string;
  /** code, or a note when FESTIM takes no such parameter */
  festim: { code: string } | { note: string; links: { label: string; href: string }[] };
}

interface Where {
  /** absolute address of the record's JSON, or of the database of main */
  url: string;
  /** the url is the whole database of main, not the file of one record */
  main: boolean;
  /** the package's database holds the record */
  inPackage: boolean;
}

const SYMBOLS: Record<string, string> = {
  diffusivity: 'D',
  solubility: 'S',
  permeability: 'P',
  recombination_coeff: 'Kr',
  dissociation_coeff: 'Kd'
};
/** the units of the normalised values, as the JSON writes them, made readable */
const UNITS: Record<string, string> = {
  diffusivity: 'm2/s',
  solubility: 'H/m3/Pa^0.5',
  permeability: 'H/m/s/Pa^0.5',
  recombination_coeff: 'm4/s',
  dissociation_coeff: 'H/m2/s/Pa'
};

function unit(entry: Entry): string {
  const { property, law } = entry.record;
  if (law === 'henry') return property === 'solubility' ? 'H/m3/Pa' : 'H/m/s/Pa';
  return UNITS[property] ?? entry.unit;
}

function validity(entry: Entry): string {
  const r = entry.range;
  if (!r) return '# temperature range not given';
  return r[0] === r[1] ? `# measured at ${r[0]} K` : `# valid from ${r[0]} to ${r[1]} K`;
}

/** A temperature to try the law at: the middle of its range */
function tryAt(entry: Entry): number {
  return entry.range ? Math.round((entry.range[0] + entry.range[1]) / 2) : 600;
}

function htm(entry: Entry): string {
  const symbol = SYMBOLS[entry.record.property] ?? 'prop';
  return [
    'import h_transport_materials as htm',
    '',
    `${symbol} = htm.get("${entry.id}")`,
    `${symbol}.value(${tryAt(entry)} * htm.ureg.K)`,
    `${symbol}.record["reported"]  # as printed`
  ].join('\n');
}

function python(entry: Entry, where: Where): string {
  const constant = entry.record.normalized.selected === 'constant';
  const read = where.main
    ? [
        '# the database of the main branch: it changes with every merge',
        `with urllib.request.urlopen("${where.url}") as f:`,
        `    record = next(r for r in json.load(f)["records"] if r["id"] == "${entry.id}")`
      ]
    : [`with urllib.request.urlopen("${where.url}") as f:`, '    record = json.load(f)["record"]'];
  const law = constant
    ? [
        `value = law["value"]["value"]  # ${unit(entry)}`,
        'temperature = law["temperature"]["value"]  # K, where it was measured',
        '',
        'print(value, temperature)'
      ]
    : [
        `pre_exp = law["pre_exp"]["value"]  # ${unit(entry)}`,
        'act_energy = law["act_energy"]["value"]  # eV',
        'k_B = 8.617333262e-5  # eV/K',
        '',
        `def value(T):  ${validity(entry).replace('# ', '# T in K, ')}`,
        '    return pre_exp * math.exp(-act_energy / (k_B * T))',
        '',
        `print(value(${tryAt(entry)}))`
      ];
  return [
    'import json',
    ...(constant ? [] : ['import math']),
    'import urllib.request',
    '',
    ...read,
    '',
    'law = record["normalized"]  # SI units; record["reported"] is as printed',
    ...law
  ].join('\n');
}

/** The unit FESTIM 2 takes each coefficient in, as pint writes it */
function festimUnit(entry: Entry): string {
  const { property, law } = entry.record;
  if (property === 'diffusivity') return 'm**2/s';
  if (property === 'solubility') return law === 'henry' ? 'particle/m**3/Pa' : 'particle/m**3/Pa**0.5';
  if (property === 'recombination_coeff') return 'm**4/s/particle';
  return 'particle/m**2/s/Pa';
}

/** Where the snippet takes the values from: the package, or else the JSON of main */
function festimValues(entry: Entry, where: Where): { imports: string[]; lines: string[]; pre: string; energy: string } {
  const symbol = SYMBOLS[entry.record.property] ?? 'prop';
  if (where.inPackage)
    return {
      imports: ['import h_transport_materials as htm'],
      lines: [`${symbol} = htm.get("${entry.id}")`],
      pre: `${symbol}.pre_exp.to("${festimUnit(entry)}").magnitude`,
      energy: `${symbol}.act_energy.to("eV/particle").magnitude`
    };
  const constant = entry.record.normalized.selected === 'constant';
  return {
    imports: ['import json', 'import urllib.request'],
    lines: [
      '# not in the Python package yet: the database of the main branch',
      `with urllib.request.urlopen("${where.url}") as f:`,
      `    record = next(r for r in json.load(f)["records"] if r["id"] == "${entry.id}")`,
      'law = record["normalized"]  # SI units, as FESTIM takes them'
    ],
    pre: constant ? 'law["value"]["value"]' : 'law["pre_exp"]["value"]',
    energy: constant ? '0' : 'law["act_energy"]["value"]'
  };
}

function festim(entry: Entry, where: Where, explorer: (property: string) => string): Snippets['festim'] {
  const { property, law, isotope, material } = entry.record;
  if (property === 'permeability')
    return {
      note: 'FESTIM 2 takes a diffusivity and a solubility rather than a permeability (P = D S).',
      links: [
        { label: `Diffusivities of ${entry.material}`, href: explorer('diffusivity') },
        { label: `Solubilities of ${entry.material}`, href: explorer('solubility') }
      ]
    };
  const { imports, lines, pre, energy } = festimValues(entry, where);
  const constant = entry.record.normalized.selected === 'constant';
  const head = [
    'import festim as F',
    ...imports,
    '',
    `# ${entry.label}, ${constant ? `a single value, measured at ${entry.range?.[0]} K` : validity(entry).slice(2)}`,
    ...lines
  ];
  const surface = [
    `${isotope} = F.Species("${isotope}")`,
    'surface = F.SurfaceSubdomain1D(id=1, x=0)',
    '# FESTIM: flux of atoms = 2 (k_r c^2 - k_d P) for H + H. Papers differ on whether',
    '# their coefficient gives the flux of atoms or of molecules: check the source.'
  ];
  // one argument a line, the comma before its comment
  const argument = (a: string) => {
    const [value, comment] = a.split('  # ');
    return `    ${value},${comment ? `  # ${comment}` : ''}`;
  };
  const call = (name: string, args: string[]) => [`${name}(`, ...args.map(argument), ')'];
  switch (property) {
    case 'diffusivity':
      return { code: [...head, ...call('material = F.Material', [`D_0=${pre}`, `E_D=${energy}`, `name="${material}"`])].join('\n') };
    case 'solubility':
      return {
        code: [
          ...head,
          '# add D_0 and E_D from a diffusivity record',
          ...call('material = F.Material', [
            `K_S_0=${pre}`,
            `E_K_S=${energy}`,
            `solubility_law="${law === 'henry' ? 'henry' : 'sievert'}"`,
            `name="${material}"`
          ])
        ].join('\n')
      };
    case 'recombination_coeff':
      return {
        code: [
          ...head,
          ...surface,
          ...call('bc = F.SurfaceReactionBC', [
            `reactant=[${isotope}, ${isotope}]`,
            'gas_pressure=0  # Pa: recombination only',
            `k_r0=${pre}`,
            `E_kr=${energy}`,
            'k_d0=0',
            'E_kd=0',
            'subdomain=surface'
          ])
        ].join('\n')
      };
    default:
      return {
        code: [
          ...head,
          ...surface,
          'pressure = 1e5  # Pa: the pressure of your problem',
          ...call('bc = F.SurfaceReactionBC', [
            `reactant=[${isotope}, ${isotope}]`,
            'gas_pressure=pressure',
            'k_r0=0  # add k_r0 and E_kr from a recombination record',
            'E_kr=0',
            `k_d0=${pre}`,
            `E_kd=${energy}`,
            'subdomain=surface'
          ])
        ].join('\n')
      };
  }
}

export function snippets(entry: Entry, where: Where, explorer: (property: string) => string): Snippets {
  return {
    ...(where.inPackage ? { htm: htm(entry) } : {}),
    python: python(entry, where),
    festim: festim(entry, where, explorer)
  };
}
