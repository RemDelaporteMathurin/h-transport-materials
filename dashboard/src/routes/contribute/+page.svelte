<script lang="ts">
  // The contribution wizard: step by step, it fills the new-record issue form of
  // the repository, then opens it on GitHub. The bot reads that issue as any
  // other and opens a pull request; the wizard itself writes nothing.
  import { onDestroy, onMount, untrack } from 'svelte';
  import { resolve } from '$app/paths';
  import ArrowLeft from '@lucide/svelte/icons/arrow-left';
  import ArrowRight from '@lucide/svelte/icons/arrow-right';
  import Check from '@lucide/svelte/icons/check';
  import Copy from '@lucide/svelte/icons/copy';
  import ExternalLink from '@lucide/svelte/icons/external-link';
  import RotateCcw from '@lucide/svelte/icons/rotate-ccw';
  import { entries as toEntries, type Entry } from '#lib/data/entries.ts';
  import { loadContribute, loadDatabase, loadMain, loadSite } from '#lib/data/load.ts';
  import type { ContributeData, SiteData } from '#lib/data/types.ts';
  import type { Dataset } from '#lib/overlay.ts';
  import { newFigure } from '#lib/digitize.ts';
  import { energy, number } from '#lib/format.ts';
  import {
    asksFor,
    cleanDoi,
    conversion,
    crossref,
    fields,
    FORM,
    fromAddress,
    givesLaw,
    givesPoints,
    isDoi,
    isNewMaterial,
    issueAddress,
    knownMaterial,
    lawOf,
    materialCode,
    materialOf,
    NEW_DRAFT,
    OTHER_MATERIAL,
    pointRows,
    preview,
    problems,
    propertyOf,
    samePaper,
    STEPS,
    title,
    unitsOf,
    type Draft,
    type Paper
  } from '#lib/wizard.ts';
  import Digitizer from '#lib/components/Digitizer.svelte';
  import HelpLink from '#lib/components/HelpLink.svelte';
  import Plot from '#lib/components/Plot.svelte';
  import type { PageProps } from './$types';

  let { data }: PageProps = $props();

  const KEPT = 'htm-wizard';

  let site = $state.raw<SiteData | null>(null);
  let form = $state.raw<ContributeData | null>(null);
  let entries = $state.raw<Entry[]>([]);
  let error = $state('');
  let draft = $state<Draft>({});
  let step = $state(0);
  /** a step the reader tried to leave with something missing: its problems show */
  let tried = $state(-1);
  let ready = $state(false);

  // ---- loading, and where the wizard was opened from ----
  onMount(async () => {
    try {
      const [loaded, contribute] = await Promise.all([loadSite(), loadContribute()]);
      site = loaded;
      form = contribute;
      const kept = JSON.parse(sessionStorage.getItem(KEPT) ?? 'null') as { draft: Draft; step: number } | null;
      const start = fromAddress(location.search, contribute, loaded);
      // an address that says where to start begins a new record; otherwise the tab goes on with its own
      if (Object.keys(start).length || !kept) {
        draft = { ...NEW_DRAFT, ...start };
        step = 0;
      } else {
        draft = kept.draft;
        step = kept.step;
      }
      ready = true;
      // the newest records: those of main when the site has them
      entries = toEntries(await (loaded.dev ? loadMain() : loadDatabase()), loaded);
    } catch (e) {
      error = e instanceof Error ? e.message : String(e);
    }
  });
  $effect(() => {
    const kept = JSON.stringify({ draft, step });
    if (ready) untrack(() => sessionStorage.setItem(KEPT, kept));
  });

  // ---- the paper ----
  let found = $state<Paper | null>(null);
  let lookup = $state<'idle' | 'looking' | 'found' | 'unknown' | 'failed'>('idle');
  const doi = $derived(cleanDoi(draft.doi ?? ''));
  $effect(() => {
    const asked = doi;
    found = null;
    if (!isDoi(asked)) {
      lookup = 'idle';
      return;
    }
    lookup = 'looking';
    const controller = new AbortController();
    const timer = setTimeout(async () => {
      try {
        found = await crossref(asked, controller.signal);
        lookup = found ? 'found' : 'unknown';
      } catch {
        if (!controller.signal.aborted) lookup = 'failed';
      }
    }, 400);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  });
  const fromPaper = $derived(isDoi(doi) ? entries.filter((e) => e.source.doi?.toLowerCase() === doi.toLowerCase()) : []);

  // ---- what it measures ----
  const property = $derived(site ? propertyOf(draft, site.properties) : undefined);
  const law = $derived(lawOf(draft, property));
  const lawInfo = $derived(property?.laws.find((l) => l.id === (law ?? null)) ?? (property?.laws.length === 1 ? property.laws[0] : undefined));
  const materialsByKind = $derived.by(() => {
    if (!site || !form) return [];
    const ids = form.fields.material?.options?.filter((o) => o !== OTHER_MATERIAL) ?? [];
    return site.material_groups
      .map((group) => ({
        group,
        members: ids
          .filter((id) => (site!.materials[id]?.group ?? 'Other') === group)
          .map((id) => ({ id, name: site!.materials[id]?.name ?? id }))
          .sort((a, b) => a.name.localeCompare(b.name))
      }))
      .filter((g) => g.members.length);
  });

  // ---- the values ----
  const suggested = $derived(form ? unitsOf(form, property?.id, law).filter((u) => u.suggested !== false) : []);
  const converts = $derived(form && site ? conversion(draft, form, site.properties) : null);
  const ofMaterial = $derived(form ? materialOf(draft, form) : undefined);
  const known = $derived(form ? knownMaterial(draft, form) : null);
  const formula = $derived(form?.material_kinds[draft.material_kind ?? ''] ?? null);
  const code = $derived(form ? materialCode(draft, form) : '');
  const table = $derived(pointRows(draft.points ?? ''));
  const width = $derived(table.rows[0]?.length ?? 0);
  const shown = $derived(form && site ? preview(draft, form, site.properties) : null);
  const existing = $derived(
    property && draft.material
      ? entries.filter((e) => !e.deprecated && e.record.property === property.id && (e.record.law ?? null) === (law ?? null) && e.record.material === draft.material)
      : []
  );
  const colours = $derived(new Map(existing.map((e) => [e.id, 'var(--series-1)'])));
  const own = $derived.by<Dataset[]>(() => {
    if (!shown || !property) return [];
    const out: Dataset[] = [];
    if (shown.points?.T.length) out.push({ id: 'points', name: 'Your points', property: property.id, law: law ?? null, T: shown.points.T, y: shown.points.y });
    if (shown.law) {
      const name = draft.form === FORM.both ? "The authors' fit, as typed" : 'Your law, as typed';
      out.push({ id: 'law', name, property: property.id, law: law ?? null, T: [], y: [], given: shown.law });
    }
    return out;
  });

  async function readFile(file: File | undefined) {
    if (file) draft.points = await file.text();
  }

  /** the figure the points are read from: kept while the page is open, whatever the step */
  let figure = $state(newFigure());
  function forgetFigure() {
    if (figure.url) URL.revokeObjectURL(figure.url);
    figure = newFigure();
  }
  onDestroy(forgetFigure);

  // ---- moving between steps ----
  const now = $derived(form && site ? problems(step, draft, form, site.properties) : []);
  let heading = $state<HTMLElement>();
  function go(to: number) {
    if (to > step && now.length) {
      tried = step;
      return;
    }
    tried = -1;
    step = to;
    queueMicrotask(() => heading?.focus());
  }
  const blocked = (k: number) => form && site && [...Array(k).keys()].some((s) => problems(s, draft, form!, site!.properties).length > 0);

  // ---- sending ----
  const values = $derived(form && site ? fields(draft, form, site.properties) : {});
  const issueTitle = $derived(site ? title(draft, site, found) : '');
  const issue = $derived(form && site ? issueAddress(site.repository, form, values, issueTitle) : null);
  let copied = $state(false);
  async function copyPoints() {
    await navigator.clipboard.writeText(draft.points ?? '');
    copied = true;
  }
  function startAgain(from: Draft = NEW_DRAFT) {
    draft = { ...from };
    copied = false;
    forgetFigure();
    step = 0;
    tried = -1;
  }

  const f = (id: string) => form?.fields[id];
</script>

{#snippet conversionFields(all: boolean)}
  {@const asked = (id: string) => all || asksFor(id, converts!.needs)}
  {#if asked('gas_reference')}
    <label class="field">
      <span>{f('gas_reference')?.label}</span>
      <select bind:value={draft.gas_reference}>
        <option value={undefined} disabled>Choose</option>
        {#each f('gas_reference')?.options ?? [] as o (o)}<option value={o}>{o}</option>{/each}
      </select>
      <small>What the paper means by STP or NTP: papers do not all mean the same. If it does not say, HTM takes {f('gas_reference')?.options?.[0]}, and says so in the record.</small>
    </label>
  {/if}
  {#if asked('density')}
    <label class="field">
      <span>{f('density')?.label}{#if ofMaterial?.density}{' '}<em>(optional)</em>{/if}</span>
      <input type="text" bind:value={draft.density} placeholder={f('density')?.placeholder} />
      <small>{ofMaterial?.density ? `With its unit. Empty: ${number(ofMaterial.density)} g/cm³, the density HTM has.` : 'With its unit. HTM has no single density of this material.'}</small>
    </label>
  {/if}
  {#if asked('molar_mass')}
    <label class="field">
      <span>{f('molar_mass')?.label}{#if ofMaterial?.molar_mass}{' '}<em>(optional)</em>{/if}</span>
      <input type="text" bind:value={draft.molar_mass} placeholder={f('molar_mass')?.placeholder} />
      <small>The mean mass per mole of atoms, with its unit. {ofMaterial?.molar_mass ? `Empty: ${number(ofMaterial.molar_mass)} g/mol, from the composition HTM has.` : 'HTM has no composition of this material.'}</small>
    </label>
  {/if}
  {#if draft.density?.trim() && asked('density') || draft.molar_mass?.trim() && asked('molar_mass')}
    <label class="field">
      <span>{f('conversion_source')?.label}</span>
      <input type="text" bind:value={draft.conversion_source} placeholder={f('conversion_source')?.placeholder} />
      <small>A place in the paper, or another reference.</small>
    </label>
  {/if}
{/snippet}

<svelte:head>
  <title>Contribute a record | H-Transport Materials</title>
  <meta name="description" content="Add a hydrogen transport property from a paper to H-Transport Materials, step by step." />
</svelte:head>

<div class="page">
  <h1>Contribute a record</h1>
  <p class="intro">
    Give a property as the paper prints it: HTM does the conversions. At the end, the wizard opens the new-record form on GitHub with
    everything filled in; submitting it needs a GitHub account. A bot then writes the record and opens a pull request with a plot of
    it next to the records HTM has, and a maintainer reviews it.
    <HelpLink to="add" about="contributing a record" />
  </p>
  <noscript>
    <p class="notice">The wizard needs JavaScript. <a href="{data.repository}/issues/new?template=new-record.yml" rel="external">The GitHub form</a> asks the same questions.</p>
  </noscript>

  {#if error}
    <p class="notice" role="alert">
      The wizard could not load ({error}). Reload the page, or use <a href="{data.repository}/issues/new?template=new-record.yml" rel="external">the GitHub form</a>.
    </p>
  {/if}

  {#if form && site}
    <ol class="steps" aria-label="Steps">
      {#each STEPS as name, k (name)}
        <li aria-current={k === step ? 'step' : undefined} class:done={k < step}>
          <button type="button" class="link" disabled={k > step && Boolean(blocked(k))} onclick={() => go(k)}>
            <span class="n">{k + 1}</span>{name}
          </button>
        </li>
      {/each}
    </ol>

    <section class="step" aria-labelledby="step-title">
      <h2 id="step-title" tabindex="-1" bind:this={heading}>{STEPS[step]}</h2>

      {#if step === 0}
        <label class="field">
          <span>{f('doi')?.label}</span>
          <input type="text" bind:value={draft.doi} placeholder={f('doi')?.placeholder} spellcheck="false" autocomplete="off" />
          <small>The paper the values come from. A link to doi.org works too.</small>
        </label>
        <div class="paper" aria-live="polite">
          {#if lookup === 'looking'}
            <p class="quiet">Looking it up at Crossref…</p>
          {:else if lookup === 'found' && found}
            <p class="found">
              <b>{found.title}</b><br />
              {found.authors.slice(0, 4).join(', ')}{found.authors.length > 4 ? ' et al.' : ''}{found.year ? ` (${found.year})` : ''}{found.journal ? `, ${found.journal}` : ''}
            </p>
            <p class="quiet small">From Crossref. If this is not the paper, check the DOI.</p>
          {:else if lookup === 'unknown'}
            <p class="caution">Crossref does not know this DOI: check it for typos. The bot looks it up at doi.org too.</p>
          {:else if lookup === 'failed'}
            <p class="quiet">Crossref could not be reached; the bot will look the DOI up.</p>
          {/if}
          {#if fromPaper.length}
            <div class="already">
              <p>HTM already has {fromPaper.length} {fromPaper.length === 1 ? 'record' : 'records'} from this paper:</p>
              <ul>
                {#each fromPaper as e (e.id)}
                  <li><a href={resolve('/records/[id]', { id: e.file })}>{e.id}</a></li>
                {/each}
              </ul>
              <p class="quiet small">If yours is one of them, there is nothing to add; to correct one, use "Propose a change" on its page.</p>
            </div>
          {/if}
        </div>
        <label class="field">
          <span>{f('location')?.label} <em>(optional)</em></span>
          <input type="text" bind:value={draft.location} placeholder={f('location')?.placeholder} />
          <small>{f('location')?.description}: it lets a verifier find the values.</small>
        </label>
      {/if}

      {#if step === 1}
        <fieldset>
          <legend>{f('property')?.label}</legend>
          <div class="choices">
            {#each site.properties as p (p.id)}
              <label class="choice"><input type="radio" name="property" value={p.form_label} bind:group={draft.property} />{p.form_label}</label>
            {/each}
          </div>
        </fieldset>
        {#if property && property.laws.length > 1}
          <fieldset>
            <legend>{f('law')?.label}</legend>
            <p class="quiet small">{f('law')?.description}</p>
            <div class="choices">
              {#each property.laws as l (l.id)}
                <label class="choice"><input type="radio" name="law" value={l.form_label} bind:group={draft.law} />{l.form_label}</label>
              {/each}
            </div>
          </fieldset>
        {/if}
        <label class="field">
          <span>{f('material')?.label}</span>
          <select aria-label={f('material')?.label} bind:value={draft.material}>
            <option value={undefined} disabled>Choose a material</option>
            {#each materialsByKind as { group, members } (group)}
              <optgroup label={group}>
                {#each members as m (m.id)}<option value={m.id}>{m.name}</option>{/each}
              </optgroup>
            {/each}
            <option value={OTHER_MATERIAL}>Not in this list</option>
          </select>
        </label>
        {#if isNewMaterial(draft)}
          <div class="new-material">
            <p class="quiet small">The bot adds the material to HTM together with your record, and a maintainer reviews both.</p>
            <label class="field">
              <span>{f('material_name')?.label}</span>
              <input type="text" bind:value={draft.material_name} placeholder={f('material_name')?.placeholder} />
              <small>{f('material_name')?.description}.</small>
            </label>
            {#if known}
              <p class="caution" aria-live="polite">
                HTM has this material: {known.name}.
                <button type="button" class="link" onclick={() => (draft.material = known.id)}>Use {known.name}</button>
              </p>
            {:else}
              <label class="field">
                <span>{f('material_kind')?.label}</span>
                <select bind:value={draft.material_kind}>
                  <option value={undefined} disabled>Choose</option>
                  {#each f('material_kind')?.options ?? [] as o (o)}<option value={o}>{o}</option>{/each}
                </select>
              </label>
              {#if formula}
                <label class="field">
                  <span>{formula === 'element' ? 'Symbol of the element' : f('material_formula')?.label}{#if draft.material_kind !== 'pure metal'}{' '}<em>(or a description)</em>{/if}</span>
                  <input type="text" aria-label={f('material_formula')?.label} bind:value={draft.material_formula} placeholder={formula === 'element' ? 'Hf' : f('material_formula')?.placeholder} spellcheck="false" />
                </label>
              {/if}
              {#if draft.material_kind}
                <label class="field">
                  <span>{f('material_description')?.label}{#if formula}{' '}<em>(optional with a formula)</em>{/if}</span>
                  <input type="text" aria-label={f('material_description')?.label} bind:value={draft.material_description} placeholder={formula ? '' : f('material_description')?.placeholder} />
                  <small>The composition as printed, saying wt.% or at.%, and how it is made.</small>
                </label>
                <label class="field">
                  <span>{f('material_code')?.label} <em>(optional)</em></span>
                  <input type="text" aria-label={f('material_code')?.label} bind:value={draft.material_code} placeholder={code} spellcheck="false" />
                  <small>
                    Letters and digits.{#if code}{' '}The identifiers of its records will start with <b>htm:{code}-</b>, and are permanent.{/if}
                  </small>
                </label>
              {/if}
            {/if}
          </div>
        {/if}
        <fieldset>
          <legend>{f('isotope')?.label}</legend>
          <div class="choices">
            {#each f('isotope')?.options ?? [] as i (i)}
              <label class="choice"><input type="radio" name="isotope" value={i} bind:group={draft.isotope} />{i}</label>
            {/each}
          </div>
        </fieldset>
        <label class="field">
          <span>{f('method')?.label}</span>
          <select bind:value={draft.method}>
            {#each f('method')?.options ?? [] as m (m)}<option value={m}>{m}</option>{/each}
          </select>
          <small>How the paper measured or computed it; unknown if you are not sure.</small>
        </label>
      {/if}

      {#if step === 2}
        <fieldset>
          <legend>{f('form')?.label}</legend>
          <div class="choices column">
            {#each f('form')?.options ?? [] as o (o)}
              <label class="choice"><input type="radio" name="form" value={o} bind:group={draft.form} />{o}</label>
            {/each}
          </div>
        </fieldset>

        <div class="values">
          <div class="inputs">
            {#if givesLaw(draft)}
              <h3>{draft.form === FORM.both ? "The authors' fit" : 'The law'}</h3>
              <p class="quiet small">value = pre-exponential factor × exp(−E / k<sub>B</sub>T). Type the numbers and units as printed.</p>
              <div class="pair">
                <label class="field"><span>{f('pre_exp')?.label}</span><input type="text" bind:value={draft.pre_exp} placeholder={f('pre_exp')?.placeholder} /></label>
                <label class="field">
                  <span>Unit</span>
                  <input type="text" list="pre-exp-units" aria-label={f('pre_exp_unit')?.label} bind:value={draft.pre_exp_unit} placeholder={suggested[0]?.label ?? f('pre_exp_unit')?.placeholder} />
                </label>
              </div>
              <datalist id="pre-exp-units">{#each suggested as u (u.label)}<option value={u.label}></option>{/each}</datalist>
              <div class="pair">
                <label class="field"><span>{f('act_energy')?.label}</span><input type="text" bind:value={draft.act_energy} placeholder={f('act_energy')?.placeholder} /></label>
                <label class="field">
                  <span>Unit</span>
                  <input type="text" list="energy-units" aria-label={f('act_energy_unit')?.label} bind:value={draft.act_energy_unit} placeholder="eV" />
                </label>
              </div>
              <datalist id="energy-units">{#each form.energy_units as u (u.label)}<option value={u.label}></option>{/each}</datalist>
              <small class="quiet">K when the paper gives E / k<sub>B</sub>.</small>
              <div class="pair three">
                <label class="field"><span>Lowest temperature</span><input type="text" bind:value={draft.t_min} placeholder={f('t_min')?.placeholder} /></label>
                <label class="field"><span>Highest temperature</span><input type="text" bind:value={draft.t_max} placeholder={f('t_max')?.placeholder} /></label>
                <label class="field">
                  <span>Unit</span>
                  <select aria-label={f('t_unit')?.label} bind:value={draft.t_unit}>{#each f('t_unit')?.options ?? [] as u (u)}<option value={u}>{u}</option>{/each}</select>
                </label>
              </div>
              <details open={Boolean(draft.pre_exp_pm || draft.act_energy_pm)}>
                <summary>The paper gives uncertainties (±)</summary>
                <label class="field"><span>{f('pre_exp_pm')?.label}</span><input type="text" bind:value={draft.pre_exp_pm} placeholder={f('pre_exp_pm')?.placeholder} /><small>{f('pre_exp_pm')?.description}</small></label>
                <label class="field"><span>{f('act_energy_pm')?.label}</span><input type="text" bind:value={draft.act_energy_pm} placeholder={f('act_energy_pm')?.placeholder} /><small>{f('act_energy_pm')?.description}</small></label>
              </details>
            {/if}

            {#if givesPoints(draft)}
              <h3>The points</h3>
              <label class="field">
                <span>{f('points')?.label}</span>
                <textarea bind:value={draft.points} rows="7" spellcheck="false" placeholder={f('points')?.placeholder}></textarea>
                <small>{f('points')?.description}</small>
              </label>
              <label class="field">
                <span>or choose a file</span>
                <input type="file" accept=".csv,.tsv,.txt,text/csv,text/plain" onchange={(e) => readFile(e.currentTarget.files?.[0])} />
              </label>
              <div class="field">
                <Digitizer bind:figure xAxes={f('x_axis')?.options ?? []} rows={table.rows.length} onuse={(read) => Object.assign(draft, read)} />
                <small>Click the points on a screenshot of the figure. For a figure with many points, <a href="https://automeris.io/WebPlotDigitizer" rel="external">WebPlotDigitizer</a> does more.</small>
              </div>
              {#if draft.points?.trim()}
                <p class="quiet small" aria-live="polite">
                  {table.rows.length} {table.rows.length === 1 ? 'row' : 'rows'} of {width} numbers{table.skipped ? `, ${table.skipped} ${table.skipped === 1 ? 'line' : 'lines'} left out` : ''}.
                </p>
              {/if}
              <div class="pair three">
                <label class="field">
                  <span>{f('x_axis')?.label}</span>
                  <select bind:value={draft.x_axis}>{#each f('x_axis')?.options ?? [] as o (o)}<option value={o}>{o}</option>{/each}</select>
                </label>
                <label class="field">
                  <span>{f('y_scale')?.label}</span>
                  <select bind:value={draft.y_scale}>{#each f('y_scale')?.options ?? [] as o (o)}<option value={o}>{o}</option>{/each}</select>
                </label>
                <label class="field">
                  <span>{f('y_unit')?.label}</span>
                  <input type="text" list="y-units" bind:value={draft.y_unit} placeholder={suggested[0]?.label ?? f('y_unit')?.placeholder} />
                </label>
              </div>
              <datalist id="y-units">{#each suggested as u (u.label)}<option value={u.label}></option>{/each}</datalist>
              {#if width > 2}
                <label class="field">
                  <span>{f('error_bars')?.label}</span>
                  <select bind:value={draft.error_bars}>
                    <option value={undefined} disabled>Choose</option>
                    {#each f('error_bars')?.options ?? [] as o (o)}<option value={o}>{o}</option>{/each}
                  </select>
                  <small>{f('error_bars')?.description}</small>
                </label>
              {/if}
              <label class="field"><span>{f('digitised_from')?.label} <em>(optional)</em></span><input type="text" bind:value={draft.digitised_from} placeholder={f('digitised_from')?.placeholder} /></label>
            {/if}

            {#if (givesPoints(draft) && width > 2) || (givesLaw(draft) && (draft.pre_exp_pm || draft.act_energy_pm))}
              <label class="field">
                <span>{f('meaning')?.label}</span>
                <select bind:value={draft.meaning}>
                  <option value={undefined} disabled>Choose</option>
                  {#each f('meaning')?.options ?? [] as o (o)}<option value={o}>{o}</option>{/each}
                </select>
              </label>
            {/if}

            {#if converts?.needs.size}
              <h3>To convert the unit</h3>
              {@render conversionFields(false)}
            {:else if converts?.unknown}
              <details open={Boolean(draft.gas_reference || draft.density || draft.molar_mass)}>
                <summary>Only if the unit counts a volume of gas, an atomic fraction, or is per gram of material</summary>
                {@render conversionFields(true)}
              </details>
            {/if}

            {#if draft.form === FORM.both}
              <label class="field">
                <span>{f('fit_choice')?.label}</span>
                <select bind:value={draft.fit_choice}>{#each f('fit_choice')?.options ?? [] as o (o)}<option value={o}>{o}</option>{/each}</select>
              </label>
              {#if draft.fit_choice && !draft.fit_choice.startsWith('Let HTM')}
                <label class="field"><span>{f('fit_note')?.label}</span><input type="text" bind:value={draft.fit_note} placeholder={f('fit_note')?.placeholder} /></label>
              {/if}
            {/if}
          </div>

          {#if draft.form}
            <div class="preview">
              <h3>Preview</h3>
              {#if property && lawInfo}
                <p class="quiet small">
                  {#if existing.length}
                    In blue, the {existing.length} {existing.length === 1 ? 'record' : 'records'} HTM has of this {property.label.toLowerCase()} in {site.materials[draft.material ?? '']?.name}; the others are yours.
                  {:else}
                    HTM has no {property.label.toLowerCase()} of this material yet: yours would be the first.
                  {/if}
                  A factor of 1000 away from the others usually means a unit to check.
                </p>
                <Plot entries={existing} {property} unit={lawInfo.unit} {colours} mean={null} inverse={true} showPoints={true} focus={null} table={false} {own} ownFit={Boolean(shown?.points)} />
                {#if shown?.law}
                  <p class="small">As read: {number(shown.law.preExp)} {lawInfo.unit}, {energy(shown.law.energy)} eV.</p>
                {/if}
                {#if shown?.points && draft.form === FORM.both}
                  <p class="quiet small">The dashed line is HTM's fit of your points; the build compares it with the authors' fit.</p>
                {/if}
                {#each shown?.notes ?? [] as note (note)}<p class="quiet small">{note}</p>{/each}
              {:else}
                <p class="quiet small">Choose the property and the material (step 2) to see the records HTM has.</p>
              {/if}
            </div>
          {/if}
        </div>
      {/if}

      {#if step === 3}
        <p class="quiet">All optional, but they help a verifier.</p>
        <label class="field"><span>{f('sample_form')?.label}</span><input type="text" bind:value={draft.sample_form} placeholder={f('sample_form')?.placeholder} /></label>
        <label class="field"><span>{f('sample_purity')?.label}</span><input type="text" bind:value={draft.sample_purity} placeholder={f('sample_purity')?.placeholder} /></label>
        <label class="field"><span>{f('sample_surface')?.label}</span><input type="text" bind:value={draft.sample_surface} placeholder={f('sample_surface')?.placeholder} /></label>
        <label class="field">
          <span>{f('notes')?.label} (optional)</span>
          <textarea bind:value={draft.notes} rows="4"></textarea>
          <small>{f('notes')?.description}</small>
        </label>
        <label class="field">
          <span>{f('orcid')?.label} <em>(optional)</em></span>
          <input type="text" bind:value={draft.orcid} placeholder={f('orcid')?.placeholder} />
          <small>{f('orcid')?.description}.</small>
        </label>
      {/if}

      {#if step === 4 && issue}
        <p>This is what the form on GitHub will hold. Check it against the paper.</p>
        <dl class="review">
          <div><dt>Title</dt><dd>{issueTitle}</dd></div>
          {#each Object.keys(form.fields).filter((id) => values[id] && id !== 'points') as id (id)}
            <div><dt>{f(id)?.label}</dt><dd>{id === 'material' ? (site.materials[values[id]!]?.name ?? values[id]) : values[id]}</dd></div>
          {/each}
          {#if values.points}
            <div><dt>{f('points')?.label}</dt><dd>{table.rows.length} rows</dd></div>
          {/if}
        </dl>
        <ol class="then">
          <li>Open the form: it is filled in. Sign in to GitHub if asked.</li>
          {#if issue.pointsLeftOut}
            <li>
              The points are too many for the address of the form: copy them, then paste them in its <b>Data points</b> field.
              <button type="button" class="button" onclick={copyPoints}>{#if copied}<Check />Copied{:else}<Copy />Copy the points{/if}</button>
            </li>
          {/if}
          <li>Tick the two checks at the bottom of the form, then <b>Create</b>.</li>
          <li>The bot answers on the issue within a few minutes, with a plot and the record it wrote, or with what it could not read: edit the issue to fix it.</li>
        </ol>
        <p class="send">
          <a class="button primary" href={issue.href} rel="external" target="_blank">Open the filled form on GitHub<ExternalLink /></a>
          <button type="button" class="link" onclick={() => startAgain(samePaper(draft))}><RotateCcw />Another record from this paper</button>
          <button type="button" class="link" onclick={() => startAgain()}><RotateCcw />Start another record</button>
        </p>
      {/if}

      {#if tried === step && now.length}
        <div class="problems" role="alert">
          <p>Before going on:</p>
          <ul>{#each now as p (p)}<li>{p}</li>{/each}</ul>
        </div>
      {/if}

      <div class="nav">
        {#if step > 0}<button type="button" class="button" onclick={() => go(step - 1)}><ArrowLeft />Back</button>{/if}
        {#if step < STEPS.length - 1}<button type="button" class="button primary" onclick={() => go(step + 1)}>Next<ArrowRight /></button>{/if}
      </div>
    </section>
    <p class="quiet small aside">
      The paper is looked up at Crossref from your browser; nothing else leaves this page until you open the form. What you type, and a figure you read points from, stay in this tab.
      Prefer GitHub's own form? <a href="{site.repository}/issues/new?template=new-record.yml" rel="external">Open it empty</a>.
    </p>
  {:else if !error}
    <p class="quiet" aria-live="polite">Loading…</p>
  {/if}
</div>

<style>
  .page {
    max-width: 1100px;
    padding: 20px var(--gutter) 40px;
  }
  h1 {
    font-size: 28px;
    font-weight: 650;
  }
  h2 {
    margin: 0 0 12px;
    font-size: 21px;
    font-weight: 600;
  }
  h2:focus {
    outline: none;
  }
  h3 {
    margin: 18px 0 4px;
    font-size: 17px;
    font-weight: 600;
  }
  .intro {
    max-width: 75ch;
  }
  .small {
    font-size: 14px;
  }
  .notice {
    margin: 12px 0;
    padding: 8px 12px;
    border-radius: 4px;
    background: var(--caution-wash);
  }
  .caution {
    color: var(--caution);
  }
  .steps {
    display: flex;
    flex-wrap: wrap;
    gap: 4px 18px;
    margin: 20px 0 0;
    padding: 0 0 10px;
    border-bottom: 1px solid var(--rule);
    list-style: none;
  }
  .steps button {
    display: inline-flex;
    align-items: center;
    gap: 7px;
    color: var(--ink-2);
    text-decoration: none;
  }
  .steps button:disabled {
    cursor: default;
    opacity: 0.55;
  }
  .steps .n {
    display: inline-grid;
    place-items: center;
    width: 24px;
    height: 24px;
    border: 1px solid var(--rule);
    border-radius: 50%;
    font-size: 13px;
  }
  .steps .done .n {
    border-color: var(--accent);
    color: var(--accent);
  }
  .steps [aria-current='step'] button {
    color: var(--ink);
    font-weight: 600;
  }
  .steps [aria-current='step'] .n {
    border-color: var(--accent);
    background: var(--accent);
    color: var(--page);
  }
  .step {
    padding: 18px 0 0;
  }
  .field {
    display: flex;
    flex-direction: column;
    gap: 4px;
    max-width: 640px;
    margin: 0 0 14px;
  }
  .field > :global(.button) {
    align-self: flex-start;
  }
  .field > span {
    font-weight: 600;
  }
  .field em {
    color: var(--ink-2);
    font-style: normal;
    font-weight: 400;
  }
  .field small,
  small.quiet {
    color: var(--ink-2);
    font-size: 14px;
  }
  input[type='text'],
  select,
  textarea {
    min-height: 36px;
    padding: 6px 8px;
    border: 1px solid var(--rule);
    border-radius: 4px;
    background: var(--page);
    color: var(--ink);
    font: inherit;
  }
  textarea {
    font-family: var(--mono);
    font-size: 14px;
  }
  .new-material {
    margin: 0 0 16px;
    padding-left: 14px;
    border-left: 3px solid var(--rule);
  }
  fieldset {
    margin: 0 0 14px;
    padding: 0;
    border: 0;
  }
  legend {
    margin-bottom: 6px;
    font-weight: 600;
  }
  .choices {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
  }
  .choices.column {
    flex-direction: column;
    align-items: flex-start;
  }
  .choice {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    padding: 7px 12px;
    border: 1px solid var(--rule);
    border-radius: 4px;
    cursor: pointer;
  }
  .choice:has(input:checked) {
    border-color: var(--accent);
    background: var(--accent-wash);
  }
  .choice:has(input:focus-visible) {
    outline: 2px solid var(--accent);
    outline-offset: 1px;
  }
  .paper {
    max-width: 640px;
    margin: -4px 0 14px;
  }
  .found {
    margin: 0;
    padding: 10px 12px;
    border-left: 3px solid var(--accent);
    background: var(--accent-wash);
  }
  .already {
    margin-top: 10px;
    padding: 10px 12px;
    border: 1px solid var(--rule);
    border-radius: 4px;
  }
  .already p {
    margin: 0;
  }
  .already ul {
    margin: 6px 0;
    padding-left: 20px;
    font-family: var(--mono);
    font-size: 14px;
  }
  .values {
    display: grid;
    grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
    gap: 28px;
  }
  @media (max-width: 860px) {
    .values {
      grid-template-columns: minmax(0, 1fr);
    }
  }
  .pair {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 12px;
  }
  .pair.three {
    grid-template-columns: 1fr 1fr 1fr;
  }
  .pair .field {
    margin-bottom: 8px;
  }
  details {
    margin: 4px 0 12px;
  }
  summary {
    margin-bottom: 8px;
    color: var(--accent);
    cursor: pointer;
  }
  .preview {
    min-width: 0;
  }
  .review {
    display: grid;
    grid-template-columns: max-content 1fr;
    gap: 4px 18px;
    max-width: 820px;
    margin: 12px 0;
  }
  .review div {
    display: contents;
  }
  .review dt {
    color: var(--ink-2);
  }
  .review dd {
    margin: 0;
    overflow-wrap: anywhere;
    white-space: pre-wrap;
  }
  .then {
    max-width: 75ch;
    padding-left: 22px;
  }
  .then li {
    margin: 4px 0;
  }
  .send {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 16px;
    margin-top: 16px;
  }
  .problems {
    max-width: 640px;
    margin: 12px 0;
    padding: 8px 14px;
    border-radius: 4px;
    background: var(--caution-wash);
  }
  .problems p,
  .problems ul {
    margin: 4px 0;
  }
  .nav {
    display: flex;
    gap: 10px;
    margin-top: 18px;
  }
  .nav .button {
    justify-content: center;
    min-width: 84px;
  }
  .primary {
    border-color: var(--accent);
    background: var(--accent);
    color: var(--page);
    font-weight: 600;
  }
  .primary:hover {
    border-color: var(--ink);
  }
  .aside {
    max-width: 75ch;
    margin-top: 28px;
  }
</style>
