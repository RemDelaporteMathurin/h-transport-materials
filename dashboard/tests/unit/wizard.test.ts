import { readFileSync } from 'node:fs';
import { describe, expect, test } from 'vitest';
import type { ContributeData, Database, SiteData } from '#lib/data/types.ts';
import { newRecord } from '#lib/contribute.ts';
import { everything } from '#lib/filters.ts';
import {
  cleanDoi,
  conversion,
  FORM,
  fields,
  fromAddress,
  isDoi,
  issueAddress,
  MAX_ADDRESS,
  paper,
  parseNumber,
  pointRows,
  preview,
  problems,
  title,
  materialCode,
  OTHER_MATERIAL,
  samePaper,
  typedQuantity,
  unitKey,
  type Draft
} from '#lib/wizard.ts';

const site = process.env.HTM_SITE ?? '../_site';
const read = <T>(path: string): T => JSON.parse(readFileSync(`${site}/${path}`, 'utf-8'));
const data = read<SiteData>('data/dashboard.json');
const form = read<ContributeData>('data/contribute.json');
const db = read<Database>('htm-data.json');

const frauenfelder: Draft = {
  doi: 'https://doi.org/10.1116/1.1492699',
  property: 'Diffusivity',
  material: 'tungsten',
  isotope: 'H',
  method: 'unknown',
  form: FORM.law,
  pre_exp: '4.1e-3',
  pre_exp_unit: 'cm^2/s',
  act_energy: '9000',
  act_energy_unit: 'cal/mol',
  t_min: '1100',
  t_max: '2400',
  t_unit: 'K',
  x_axis: 'T (K)',
  y_scale: 'the value'
};

test('a DOI as it is pasted', () => {
  for (const pasted of ['10.1116/1.1492699', ' doi:10.1116/1.1492699', 'https://doi.org/10.1116/1.1492699', 'http://dx.doi.org/10.1116/1.1492699']) {
    expect(cleanDoi(pasted)).toBe('10.1116/1.1492699');
  }
  expect(isDoi('10.1116/1.1492699')).toBe(true);
  expect(isDoi('1116/1.1492699')).toBe(false);
});

test('numbers as the bot reads them', () => {
  // the cases of contribute.parse_number
  expect(parseNumber('4.1e-3')).toBe(4.1e-3);
  expect(parseNumber('4.1 × 10^-3')).toBeCloseTo(4.1e-3, 15);
  expect(parseNumber('4.1x10⁻³')).toBeCloseTo(4.1e-3, 15);
  expect(parseNumber('4,1e-3')).toBe(4.1e-3);
  expect(parseNumber('−0.5')).toBe(-0.5);
  expect(parseNumber('about 3')).toBeNull();
});

test('the paper from Crossref', () => {
  expect(
    paper({ title: ['A title '], author: [{ given: 'Jane', family: 'Doe' }, { name: 'The ITER team' }], issued: { 'date-parts': [[2020, 3]] }, 'container-title': ['Journal of Nuclear Materials'] })
  ).toEqual({ title: 'A title', authors: ['Jane Doe', 'The ITER team'], year: 2020, journal: 'Journal of Nuclear Materials' });
  expect(paper({})).toEqual({ title: '[no title at Crossref]', authors: [], year: null, journal: null });
});

describe('each step says what it needs', () => {
  const at = (step: number, draft: Draft) => problems(step, draft, form, data.properties);
  test('a DOI', () => {
    expect(at(0, {})).toEqual(['Give the DOI of the paper.']);
    expect(at(0, { doi: 'tungsten 1969' })).toHaveLength(1);
    expect(at(0, frauenfelder)).toEqual([]);
  });
  test('the law of a solubility, and nothing else', () => {
    expect(at(1, { property: 'Solubility', material: 'tungsten', isotope: 'H' })).toEqual(['Choose the law of the solubility.']);
    expect(at(1, { property: 'Solubility', law: "Henry's law (pressure)", material: 'tungsten', isotope: 'H' })).toEqual([]);
    expect(at(1, frauenfelder)).toEqual([]);
  });
  test('the values of a law', () => {
    expect(at(2, frauenfelder)).toEqual([]);
    expect(at(2, { ...frauenfelder, pre_exp: 'four' })).toEqual(['Give the pre-exponential factor as a number, like 4.1e-3.']);
    expect(at(2, { ...frauenfelder, t_max: '' })).toEqual(['Give both ends of the temperature range, or neither.']);
    expect(at(2, { ...frauenfelder, t_min: '2400', t_max: '1100' })).toEqual(['The lowest temperature must be below the highest.']);
    expect(at(2, { ...frauenfelder, pre_exp_pm: '10%' })).toEqual(['Say what the ± are.']);
  });
  test('points, their unit and their error bars', () => {
    const points = { ...frauenfelder, form: FORM.points, points: '1100, 1e-9\n1300, 2e-9', y_unit: 'm^2/s' };
    expect(at(2, points)).toEqual([]);
    expect(at(2, { ...points, points: '1100, 1e-9' })).toEqual(['Paste at least two rows of points.']);
    expect(at(2, { ...points, points: '1100, 1e-9, 1e-10\n1300, 2e-9, 1e-10' })).toEqual([
      'Say what the error bar columns hold.',
      'Say what the error bars are.'
    ]);
  });
  test('a material that HTM does not have is described', () => {
    const start = { property: 'Diffusivity', isotope: 'H', material: OTHER_MATERIAL };
    const erbia = { ...start, material_name: 'Erbium oxide', material_kind: 'ceramic or compound', material_formula: 'Er2O3' };
    expect(at(1, start)).toEqual(['Give the name of the material.', 'Choose the kind of material.']);
    expect(at(1, erbia)).toEqual([]);
    expect(at(1, { ...erbia, material_formula: 'Er₂O₃' })).toEqual([]);
    expect(at(1, { ...erbia, material_formula: '' })).toEqual(['Give the chemical formula or a description of the material.']);
    for (const wrong of ['er2o3', 'Xx2O3', 'Er(OH)3']) expect(at(1, { ...erbia, material_formula: wrong })).toHaveLength(1);
    expect(at(1, { ...erbia, material_code: 'Er-2' })).toHaveLength(1);
    expect(at(1, { ...erbia, material_code: 'w' })).toEqual(['w is the short code of Tungsten: choose it in the list if it is your material, or give another code.']);
    const steel = { ...start, material_name: 'CNA9', material_kind: 'steel' };
    expect(at(1, steel)).toHaveLength(1);
    expect(at(1, { ...steel, material_description: 'Fe-8.7Cr (wt.%)' })).toEqual([]);
    expect(at(1, { ...start, material_name: 'Hafnium', material_kind: 'pure metal', material_formula: 'HfC' })).toHaveLength(1);
    expect(at(1, { ...start, material_name: 'EUROFER-97' })).toEqual(['HTM has this material: choose EUROFER97 in the list.']);
  });
  test('an ORCID', () => {
    expect(at(3, { orcid: '1234' })).toHaveLength(1);
    expect(at(3, { orcid: '0000-0002-1825-0097' })).toEqual([]);
  });
});

describe('the preview', () => {
  test('reads a law as the build does: Frauenfelder 1969 gives the record HTM has', () => {
    const record = db.records.find((r) => r.id === 'htm:W-D-H-frauenfelder1969')!;
    const n = record.normalized as { pre_exp: { value: number }; act_energy: { value: number }; range: { value: [number, number] } };
    const shown = preview(frauenfelder, form, data.properties);
    expect(shown.law!.preExp).toBeCloseTo(n.pre_exp.value, 15);
    expect(shown.law!.energy).toBeCloseTo(n.act_energy.value, 12);
    expect(shown.law!.range).toEqual(n.range.value);
    expect(shown.notes).toEqual([]);
  });
  test('a unit it does not know is left to the bot', () => {
    const shown = preview({ ...frauenfelder, pre_exp_unit: 'ft^2/h' }, form, data.properties);
    expect(shown.law).toBeNull();
    expect(shown.notes).toEqual(['The preview does not know the unit ft^2/h: the bot will convert it.']);
  });
  test('a unit it does not know, typed for the law and the points, is said once', () => {
    const draft = { ...frauenfelder, form: FORM.both, pre_exp_unit: 'ft^2/h', points: '1000, 1\n2000, 2', y_unit: 'ft^2/h' };
    expect(preview(draft, form, data.properties).notes).toEqual(['The preview does not know the unit ft^2/h: the bot will convert it.']);
  });
  test('points in 1000/T and ln, in cm²/s', () => {
    const draft = { ...frauenfelder, form: FORM.points, points: 'x, ln y\n1.0, -20\n0.5, -18', x_axis: '1000/T (1/K)', y_scale: 'ln(value)', y_unit: 'cm^2/s' };
    const shown = preview(draft, form, data.properties);
    expect(shown.points!.T).toEqual([1000, 2000]);
    expect(shown.points!.y[0]).toBeCloseTo(Math.exp(-20) * 1e-4, 20);
  });
});

describe('units that need more than a factor', () => {
  const gas: Draft = {
    ...frauenfelder,
    property: 'Permeability',
    law: "Sieverts' law (pressure^0.5)",
    material: 'nickel',
    pre_exp: '2.6e-9',
    pre_exp_unit: 'm³(STP)/m/s/√Pa',
    act_energy: '62.7',
    act_energy_unit: 'kJ/mol',
    gas_reference: '0 °C and 1 atm'
  };
  const fraction: Draft = { ...gas, property: 'Solubility', pre_exp: '2', pre_exp_unit: 'at. %/atm^1/2', density: '8.9 g/cm³', conversion_source: 'Table 1' };
  const at = (draft: Draft) => problems(2, draft, form, data.properties);
  const law = (draft: Draft) => preview(draft, form, data.properties).law;
  const N = 6.02214076e23;

  test('a unit is the same whatever the way it is written', () => {
    const same = ['m^3(STP)/m/s/Pa^0.5', 'm³(STP)/m/s/√Pa', 'm3 (STP) m-1 s-1 Pa-1/2', 'm^3 STP m⁻¹ s⁻¹ Pa⁻⁰·⁵', 'm^3(NTP)/(m s sqrt(Pa))', 'm³(STP)·m⁻¹·s⁻¹·Pa^(-0.5)'];
    expect(new Set(same.map(unitKey)).size).toBe(1);
    const different = [same[0]!, 'm^3/m/s/Pa^0.5', 'cm^3(STP)/m/s/Pa^0.5', 'm^3(STP)/m/s/Pa', 'mol/m/s/Pa^0.5'];
    expect(new Set(different.map(unitKey)).size).toBe(different.length);
    expect(unitKey('at.%/atm^0.5')).toBe(unitKey('atomic % atm^-0.5'));
    expect(unitKey('at.%/atm^0.5')).not.toBe(unitKey('%/atm^0.5'));
  });
  test('no two units offered are taken for one another', () => {
    for (const { units } of form.units) expect(new Set(units.map((u) => unitKey(u.label))).size).toBe(units.length);
  });
  test('a density with its unit', () => {
    expect(typedQuantity('8.9 g/cm³', form.density_units)).toBeCloseTo(8.9, 10);
    expect(typedQuantity('8900 kg m^-3', form.density_units)).toBeCloseTo(8.9, 10);
    expect(typedQuantity('8.9', form.density_units)).toBeNull();
    expect(typedQuantity('8.9 g/mol', form.density_units)).toBeNull();
  });
  test('a volume of gas', () => {
    expect(at(gas)).toEqual([]);
    expect(law(gas)!.preExp / (2.6e-9 * 44.615 * N)).toBeCloseTo(1, 4);
    expect(law({ ...gas, gas_reference: '20 °C and 1 atm' })!.preExp / (2.6e-9 * 41.571 * N)).toBeCloseTo(1, 4);
    expect(at({ ...gas, gas_reference: '' })).toEqual(['Say at which temperature and pressure the volume of gas is measured.']);
  });
  test('an atomic fraction, with the density typed or the one of HTM', () => {
    expect(at({ ...fraction, gas_reference: '' })).toEqual([]);
    expect(law(fraction)!.preExp / (((0.02 * 8.9e6) / 58.6934 / Math.sqrt(101325)) * N)).toBeCloseTo(1, 4);
    const none = { ...fraction, density: '', conversion_source: '' };
    expect(at(none)).toEqual(['Give the density of the material with its unit, like 8.9 g/cm^3.']);
    expect(law(none)).toBeNull();
    expect(at({ ...none, material: 'palladium' })).toEqual([]);
    expect(law({ ...none, material: 'palladium' })).not.toBeNull();
    expect(at({ ...fraction, conversion_source: '' })).toEqual(['Say where the density and molar mass come from.']);
    expect(at({ ...fraction, material: 'flibe' })).toHaveLength(1);
  });
  test('a unit per another pressure than those suggested', () => {
    const permeability: Draft = { ...gas, gas_reference: '', pre_exp: '4e-9', pre_exp_unit: 'mol/m/s/mbar^0.5' };
    expect(conversion(permeability, form, data.properties)).toEqual({ needs: new Set(), unknown: false });
    expect(at(permeability)).toEqual([]);
    expect(law(permeability)!.preExp / ((4e-9 / Math.sqrt(100)) * N)).toBeCloseTo(1, 4);
  });
  test('the form only gets what the unit needs, or all of it when the wizard cannot tell', () => {
    const all = { ...fraction, molar_mass: '58.69 g/mol' };
    const kept = (draft: Draft) => ['gas_reference', 'density', 'molar_mass', 'conversion_source'].filter((id) => id in fields(draft, form, data.properties));
    expect(kept(all)).toEqual(['density', 'molar_mass', 'conversion_source']);
    expect(kept({ ...all, pre_exp_unit: 'm^3(STP)/m^3/Pa^0.5' })).toEqual(['gas_reference']);
    expect(kept({ ...all, pre_exp_unit: 'mol/m^3/Pa^0.5' })).toEqual([]);
    expect(kept({ ...all, pre_exp_unit: 'L(STP)/kg/mbar^0.5' })).toHaveLength(4);
  });
});

describe('a material that HTM does not have', () => {
  const hafnium: Draft = { ...frauenfelder, material: OTHER_MATERIAL, material_name: 'Hafnium', material_kind: 'pure metal', material_formula: 'Hf' };
  test('its code, as the bot gives it', () => {
    expect(materialCode(hafnium, form)).toBe('Hf');
    expect(materialCode({ ...hafnium, material_code: ' HfX ' }, form)).toBe('HfX');
    expect(materialCode({ ...hafnium, material_name: 'zirconium hydride', material_kind: 'ceramic or compound', material_formula: 'ZrH1.6' }, form)).toBe('ZirconiumHydride');
    expect(materialCode({ ...hafnium, material_name: '9Cr-ODS steel', material_kind: 'steel' }, form)).toBe('9CrODSSteel');
  });
  test('the form gets its description, and nothing of it for a material of the list', () => {
    expect(fields(hafnium, form, data.properties)).toMatchObject({ material: OTHER_MATERIAL, material_name: 'Hafnium', material_formula: 'Hf' });
    expect(fields({ ...hafnium, material_kind: 'steel' }, form, data.properties)).not.toHaveProperty('material_formula');
    expect(Object.keys(fields({ ...hafnium, material: 'tungsten' }, form, data.properties)).filter((id) => id.startsWith('material_'))).toEqual([]);
    expect(title(hafnium, data, null)).toBe('New record: Hafnium diffusivity H');
  });
  test('an atomic fraction in a pure metal only misses the density', () => {
    const draft = { ...hafnium, property: 'Solubility', law: "Sieverts' law (pressure^0.5)", pre_exp_unit: 'at.fr/Pa^0.5' };
    expect(problems(2, draft, form, data.properties)).toEqual(['Give the density of the material with its unit, like 8.9 g/cm^3.']);
    expect(preview({ ...draft, density: '13.3 g/cm^3' }, form, data.properties).law).not.toBeNull();
  });
  test('another record from the paper keeps the material, not the values', () => {
    const next = samePaper(hafnium);
    expect(next).toMatchObject({ doi: hafnium.doi, material_name: 'Hafnium', isotope: 'H', x_axis: 'T (K)' });
    for (const id of ['property', 'pre_exp', 'pre_exp_unit', 'form']) expect(next).not.toHaveProperty(id);
  });
});

describe('the issue', () => {
  test('holds the fields of what the paper gives, and the law of a property without one', () => {
    const values = fields({ ...frauenfelder, points: '1, 2', fit_choice: 'Use the authors\' fit' }, form, data.properties);
    expect(values.doi).toBe('10.1116/1.1492699');
    expect(values.law).toBe('Not applicable (diffusivity and surface coefficients)');
    expect(values.points).toBeUndefined();
    expect(values.fit_choice).toBeUndefined();
    for (const [id, value] of Object.entries(values)) {
      const options = form.fields[id]!.options;
      if (options) expect(options).toContain(value);
    }
  });
  test('is titled with the material, the property and the paper', () => {
    const found = { title: 't', authors: ['R. Frauenfelder', 'X'], year: 1969, journal: null };
    expect(title(frauenfelder, data, found)).toBe('New record: Tungsten diffusivity H (Frauenfelder et al. 1969)');
    expect(title(frauenfelder, data, null)).toBe('New record: Tungsten diffusivity H');
  });
  test('opens the form filled in', () => {
    const values = fields(frauenfelder, form, data.properties);
    const { href, pointsLeftOut } = issueAddress('https://github.com/o/r', form, values, 'New record: x');
    const url = new URL(href);
    expect(url.pathname).toBe('/o/r/issues/new');
    expect(url.searchParams.get('template')).toBe('wizard-record.yml');
    expect(url.searchParams.get('pre_exp_unit')).toBe('cm^2/s');
    expect(url.searchParams.get('act_energy_unit')).toBe('cal/mol');
    expect(pointsLeftOut).toBe(false);
  });
  test('leaves out points too many for the address of the form', () => {
    const points = Array.from({ length: 600 }, (_, k) => `${1000 + k}, ${1e-9 * (k + 1)}`).join('\n');
    const values = fields({ ...frauenfelder, form: FORM.points, points, y_unit: 'm^2/s' }, form, data.properties);
    const { href, pointsLeftOut } = issueAddress('https://github.com/o/r', form, values, 'New record: x');
    expect(pointsLeftOut).toBe(true);
    expect(href.length).toBeLessThanOrEqual(MAX_ADDRESS);
    expect(new URL(href).searchParams.get('points')).toBeNull();
  });
});

test('the explorer and the records open the wizard on what they know', () => {
  const filters = { ...everything('solubility', data.properties), law: 'henry' as const, materials: ['tungsten'], isotopes: ['D' as const] };
  const address = newRecord(filters);
  expect(address).toBe('?property=solubility&law=henry&material=tungsten&isotope=D');
  expect(fromAddress(address, form, data)).toEqual({ property: 'Solubility', law: "Henry's law (pressure)", material: 'tungsten', isotope: 'D' });
  expect(fromAddress('?property=diffusivity&material=unobtainium&isotope=X', form, data)).toEqual({ property: 'Diffusivity' });
  expect(fromAddress('?doi=10.1116/1.1492699&method=tds', form, data)).toEqual({ doi: '10.1116/1.1492699', method: 'tds' });
});

test('a dash is an error bar that is not there: the row is still counted and drawn', () => {
  const text = '1.1, 1e-8, -, -\n1.5, 1e-9, 5e-10, 2e-9';
  expect(pointRows(text)).toEqual({ rows: [[1.1, 1e-8, NaN, NaN], [1.5, 1e-9, 5e-10, 2e-9]], skipped: 0 });
  const draft: Draft = { ...frauenfelder, form: FORM.points, points: text, x_axis: '1000/T (1/K)', y_unit: 'm^2/s' };
  expect(preview(draft, form, data.properties).points?.T).toHaveLength(2);
  // a dash instead of a value is not a point
  expect(pointRows('1.1, -\n1.5, 1e-9').skipped).toBe(1);
});
