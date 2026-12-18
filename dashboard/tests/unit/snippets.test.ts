import { spawnSync } from 'node:child_process';
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import { afterAll, describe, expect, test } from 'vitest';
import { entries as toEntries, type Entry } from '#lib/data/entries.ts';
import type { Database, SiteData } from '#lib/data/types.ts';
import { snippets } from '#lib/snippets.ts';

const site = process.env.HTM_SITE ?? '../_site';
const read = <T>(path: string): T => JSON.parse(readFileSync(`${site}/${path}`, 'utf-8'));
const data = read<SiteData>('data/dashboard.json');
const all = toEntries(read<Database>('htm-data.json'), data);
// the database of main: the one a source checkout of the package holds
const dev = toEntries(read<Database>('data/dev/htm-data.json'), data);

const explorer = (property: string) => `/?property=${property}`;
const recordFile = (e: Entry) => pathToFileURL(resolve(site, `records/${e.file}/record.json`)).href;
const mainFile = pathToFileURL(resolve(site, 'data/dev/htm-data.json')).href;
const of = (e: Entry, main = false, inPackage = true) =>
  snippets(e, { url: main ? mainFile : recordFile(e), main, inPackage }, explorer);
const first = (list: Entry[], test: (e: Entry) => boolean) => {
  const e = list.find(test);
  if (!e) throw new Error('no such record in the database');
  return e;
};
const arrhenius = (property: string, law?: string, list = all) =>
  first(list, (e) => e.record.property === property && e.record.normalized.selected !== 'constant' && (!law || e.record.law === law));
const constant = (list = all) => first(list, (e) => e.record.normalized.selected === 'constant');
const code = (f: ReturnType<typeof snippets>['festim']) => ('code' in f ? f.code : '');

describe('FESTIM 2', () => {
  test('the values are read from HTM, in the units of FESTIM', () => {
    const D = arrhenius('diffusivity');
    expect(code(of(D).festim)).toContain(`D = htm.get("${D.id}")`);
    expect(code(of(D).festim)).toContain('D_0=D.pre_exp.to("m**2/s").magnitude');
    expect(code(of(D).festim)).toContain('E_D=D.act_energy.to("eV/particle").magnitude');
    const S = code(of(arrhenius('solubility', 'sieverts')).festim);
    expect(S).toContain('K_S_0=S.pre_exp.to("particle/m**3/Pa**0.5").magnitude');
    expect(S).toContain('solubility_law="sievert"');
    const henry = code(of(arrhenius('solubility', 'henry')).festim);
    expect(henry).toContain('K_S_0=S.pre_exp.to("particle/m**3/Pa").magnitude');
    expect(henry).toContain('solubility_law="henry"');
  });
  test('no value is written in the code', () => {
    for (const e of all) expect(code(of(e).festim)).not.toContain(String(e.preExp));
  });
  test('surface coefficients come with a warning on what the flux counts', () => {
    for (const property of ['recombination_coeff', 'dissociation_coeff']) {
      const f = code(of(arrhenius(property)).festim);
      expect(f).toContain('F.SurfaceReactionBC(');
      expect(f).toContain(`reactant=[${arrhenius(property).record.isotope}, ${arrhenius(property).record.isotope}]`);
      expect(f).toContain('check the source');
    }
  });
  test('a record the package does not hold is read from the JSON of main', () => {
    const f = code(of(arrhenius('diffusivity'), true, false).festim);
    expect(f).not.toContain('import h_transport_materials');
    expect(f).toContain(mainFile);
  });
  test('a permeability leads to the diffusivities and solubilities of its material', () => {
    const f = of(arrhenius('permeability')).festim;
    expect('note' in f && f.links.map((l) => l.href)).toEqual(['/?property=diffusivity', '/?property=solubility']);
  });
});

test('the HTM lines are left out when the package does not hold the record', () => {
  expect(snippets(arrhenius('diffusivity'), { url: 'x', main: true, inPackage: false }, explorer).htm).toBeUndefined();
});

/** Runs Python, when it has the HTM package; CI always does */
const python = (() => {
  const run = (code: string, env?: NodeJS.ProcessEnv) =>
    spawnSync('python', ['-c', code], { encoding: 'utf-8', env: { ...process.env, ...env } });
  const ok = run('import h_transport_materials').status === 0;
  if (!ok && process.env.CI) throw new Error('CI needs Python with h_transport_materials');
  return ok ? run : null;
})();

describe.skipIf(!python)('the snippets run', () => {
  // FESTIM needs dolfinx: a module of the same name prints what it is given
  const fake = mkdtempSync(join(tmpdir(), 'htm-festim-'));
  writeFileSync(
    join(fake, 'festim.py'),
    [
      'import json',
      'class _Given:',
      '    def __init__(self, *args, **kwargs):',
      '        print(json.dumps({k: v for k, v in kwargs.items() if isinstance(v, (int, float, str))}))',
      'Species = SurfaceSubdomain1D = Material = SurfaceReactionBC = _Given'
    ].join('\n')
  );
  afterAll(() => rmSync(fake, { recursive: true, force: true }));
  const given = (f: ReturnType<typeof snippets>['festim']) => {
    const out = python!(code(f), { PYTHONPATH: fake });
    expect(out.status, out.stderr).toBe(0);
    return JSON.parse(out.stdout.trim().split('\n').at(-1)!) as Record<string, number | string>;
  };
  const kB = 8.617333262e-5;
  const cases = () => [arrhenius('diffusivity'), arrhenius('solubility', 'henry'), arrhenius('recombination_coeff'), constant()];

  test.each(cases().map((e) => [e.id, e]))('Python and JSON: %s', (_, e) => {
    for (const main of [false, true]) {
      const out = python!(of(e, main).python);
      expect(out.status, out.stderr).toBe(0);
      const printed = Number(out.stdout.trim().split(/\s+/)[0]);
      const law = main ? dev.find((d) => d.id === e.id)! : e;
      if (e.record.normalized.selected === 'constant') expect(printed).toBe(law.preExp);
      else {
        const T = Number(of(e).python.match(/print\(value\((\d+)\)\)/)![1]);
        expect(printed / (law.preExp * Math.exp(-law.energy / (kB * T)))).toBeCloseTo(1, 12);
      }
    }
  });
  test.each(cases().map((e) => [e.id, e]))('HTM: %s', (_, e) => {
    const out = python!(of(e).htm!);
    expect(out.status, out.stderr).toBe(0);
  });
  // the package of a source checkout holds the database of main
  const festimCases = () => [
    ['diffusivity', 'D_0', 'E_D', arrhenius('diffusivity', undefined, dev)],
    ['solubility', 'K_S_0', 'E_K_S', arrhenius('solubility', 'sieverts', dev)],
    ['Henry solubility', 'K_S_0', 'E_K_S', arrhenius('solubility', 'henry', dev)],
    ['recombination', 'k_r0', 'E_kr', arrhenius('recombination_coeff', undefined, dev)],
    ['dissociation', 'k_d0', 'E_kd', arrhenius('dissociation_coeff', undefined, dev)],
    ['single value', 'D_0', 'E_D', constant(dev)]
  ] as const;
  test.each(festimCases())('FESTIM 2, %s: the values of the database', (_, pre, energy, e) => {
    for (const inPackage of [true, false]) {
      const kwargs = given(of(e, !inPackage, inPackage).festim);
      expect(kwargs[pre] as number).toBeCloseTo(e.preExp, -Math.floor(Math.log10(e.preExp)) + 12);
      expect(kwargs[energy]).toBeCloseTo(e.energy, 12);
    }
  });
});
