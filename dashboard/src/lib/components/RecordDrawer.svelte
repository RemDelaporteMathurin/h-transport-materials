<script lang="ts">
  import type { Entry } from '#lib/data/entries.ts';
  import type { PropertyInfo } from '#lib/data/types.ts';
  import type { Difference } from '#lib/explorer.svelte.ts';
  import type { Prefill } from '#lib/contribute.ts';
  import { loadPrefill } from '#lib/data/load.ts';
  import { resolve } from '$app/paths';
  import FileCode from '@lucide/svelte/icons/file-code';
  import FileText from '@lucide/svelte/icons/file-text';
  import X from '@lucide/svelte/icons/x';
  import Citation from './Citation.svelte';
  import ContributeLinks from './ContributeLinks.svelte';
  import RecordDetails from './RecordDetails.svelte';

  interface Props {
    entry: Entry;
    property: PropertyInfo;
    difference: Difference | null;
    /** the main branch is shown, rather than the release */
    main: boolean;
    release: string;
    repository: string;
    /** git ref of the files of the database shown */
    ref: string;
    onswitch: (main: boolean) => void;
    onclose: () => void;
  }
  let { entry, property, difference, main, release, repository, ref, onswitch, onclose }: Props = $props();
  const record = $derived(entry.record);

  // the buttons wait for what the forms start with
  let prefill = $state.raw<Prefill>({});
  $effect(() => {
    let current = true;
    loadPrefill(main).then(
      (loaded) => current && (prefill = loaded),
      () => {}
    );
    return () => (current = false);
  });
</script>

<aside aria-label="Record">
  <div class="head">
    <div>
      <h2>{entry.label}</h2>
      <p>{property.label}, {entry.material}, {record.isotope}</p>
    </div>
    <button class="button close" type="button" onclick={onclose} aria-label="Close" title="Close"><X size={18} /></button>
  </div>

  <Citation {entry} />

  {#if difference}
    <p class="difference">
      {#if difference === 'added'}
        Added on main after release {release}: not released yet, and without a page of its own.
      {:else if difference === 'removed'}
        This record is in release {release} and no longer on main.
      {:else if main}
        Changed since release {release}. This is the record as it is on main, not released yet.
        <button class="link" type="button" onclick={() => onswitch(false)}>Show the released record</button>
      {:else}
        Changed on main since release {release}. The change is not released yet.
        <button class="link" type="button" onclick={() => onswitch(true)}>Show it as it is on main</button>
      {/if}
    </p>
  {/if}

  <RecordDetails {entry} inPackage={difference !== 'added'} {main} link={(id) => `#${id}`} />

  <div class="actions">
    <ContributeLinks {entry} {repository} forms={prefill[entry.id]} />
    {#if difference !== 'added'}
      <a class="button" href={resolve('/records/[id]', { id: entry.file })}>
        <FileText />Record page{difference === 'changed' && main ? ` (release ${release})` : ''}
      </a>
    {/if}
    <a class="button" href="{repository}/blob/{ref}/data/records/{entry.file}.yaml" rel="external"><FileCode />YAML file</a>
  </div>
</aside>

<style>
  aside {
    display: grid;
    align-content: start;
    gap: 16px;
    overflow-wrap: anywhere;
  }
  .head {
    display: flex;
    align-items: start;
    justify-content: space-between;
    gap: 12px;
  }
  h2 {
    font-size: 21px;
    font-weight: 650;
    line-height: 1.2;
  }
  .actions {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
  }
</style>
