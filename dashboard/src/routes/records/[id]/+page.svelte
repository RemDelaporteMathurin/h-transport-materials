<script lang="ts">
  import { resolve } from '$app/paths';
  import Download from '@lucide/svelte/icons/download';
  import FileCode from '@lucide/svelte/icons/file-code';
  import { siteFile } from '#lib/links.ts';
  import { jsonLd, title } from '#lib/metadata.ts';
  import Citation from '#lib/components/Citation.svelte';
  import ContributeLinks from '#lib/components/ContributeLinks.svelte';
  import Plot from '#lib/components/Plot.svelte';
  import RecordDetails from '#lib/components/RecordDetails.svelte';
  import type { PageProps } from './$types';

  let { data }: PageProps = $props();
  const { entry, property, file } = $derived(data);
  const yaml = $derived(`${data.repository}/blob/${data.ref}/data/records/${entry.file}.yaml`);
  const name = $derived(title(entry, property));
  let inverse = $state(true);
</script>

<svelte:head>
  <title>{name} | H-Transport Materials</title>
  <meta name="description" content="{name}. {entry.source.title}" />
  <!-- eslint-disable-next-line svelte/no-at-html-tags -->
  {@html `<script type="application/ld+json">${jsonLd(entry, property, yaml, data.version)}</` + 'script>'}
</svelte:head>

<article>
  <p><a href="{resolve('/')}#{entry.id}">Show it among the other records of {entry.material}</a></p>
  <h1>{entry.label}</h1>
  <p class="what">{property.label}, {entry.material}, {entry.record.isotope}</p>
  <Citation {entry} all />

  {#if data.difference}
    <p class="difference">
      {#if data.difference === 'changed'}
        Changed on main since release {data.version}. The change is not released yet.
        <a href="{resolve('/')}?db=main#{entry.id}">Show it as it is on main</a>
      {:else}
        This record is in release {data.version} and no longer on main.
      {/if}
    </p>
  {/if}

  <div class="columns">
    <div class="details">
      <RecordDetails {entry} inPackage link={(id) => resolve('/records/[id]', { id: id.replace(/^htm:/, '') })} />
    </div>
    <div class="figure">
      <Plot
        entries={[entry]}
        {property}
        unit={entry.unit}
        colours={new Map([[entry.id, 'var(--series-1)']])}
        mean={null}
        {inverse}
        showPoints
        focus={null}
        table={false}
      />
      <div class="switch" role="group" aria-label="Horizontal axis">
        <button type="button" aria-pressed={inverse} onclick={() => (inverse = true)}>1000/T</button>
        <button type="button" aria-pressed={!inverse} onclick={() => (inverse = false)}>T</button>
      </div>
    </div>
  </div>

  <div class="actions">
    <ContributeLinks {entry} repository={data.repository} forms={data.forms} />
    <a class="button" href={siteFile(`records/${entry.file}/record.json`)} download="{entry.file}.json" rel="external">
      <Download />Download as JSON
    </a>
    <a class="button" href={yaml} rel="external"><FileCode />YAML file</a>
  </div>

  <details>
    <summary>The record as JSON</summary>
    <pre><code>{JSON.stringify(file, null, 1)}</code></pre>
  </details>
</article>

<style>
  article {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    gap: 12px;
    max-width: 1280px;
    padding: 20px var(--gutter) 0;
    overflow-wrap: anywhere;
  }
  h1 {
    font-size: 28px;
    font-weight: 650;
    line-height: 1.2;
  }
  .what {
    margin-top: -8px;
    font-size: 18px;
  }
  .columns {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    gap: 28px;
    margin-top: 8px;
  }
  .details {
    display: grid;
    align-content: start;
    gap: 16px;
    min-width: 0;
  }
  .figure {
    min-width: 0;
    text-align: center;
  }
  @media (min-width: 960px) {
    .columns {
      grid-template-columns: minmax(0, 1fr) minmax(0, 1.2fr);
      gap: 48px;
    }
    .figure {
      position: sticky;
      top: 16px;
      align-self: start;
    }
  }
  .actions {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    margin-top: 8px;
  }
  details {
    padding-top: 12px;
    border-top: 1px solid var(--rule);
  }
  summary {
    cursor: pointer;
    font-weight: 600;
  }
  pre {
    margin: 10px 0 0;
    padding: 12px;
    overflow-x: auto;
    border-radius: 4px;
    background: var(--sunken);
    overflow-wrap: normal;
  }
</style>
