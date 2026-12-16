<script lang="ts">
  import type { Entry } from '#lib/data/entries.ts';
  import type { PropertyInfo } from '#lib/data/types.ts';
  import type { Difference } from '#lib/explorer.svelte.ts';
  import { issueForm, type Prefill } from '#lib/contribute.ts';
  import { loadPrefill } from '#lib/data/load.ts';
  import { siteFile } from '#lib/links.ts';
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
  const doi = $derived(record.source.doi ?? entry.source.doi);
  const people = $derived((entry.source.authors?.length ? entry.source.authors : (entry.source.editors ?? [])).map((p) => p.family));
  const authors = $derived(people.length > 4 ? `${people.slice(0, 3).join(', ')} and ${people.length - 3} others` : people.join(', '));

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
  const forms = $derived(prefill[entry.id]);
</script>

<aside aria-label="Record">
  <div class="head">
    <div>
      <h2>{entry.label}</h2>
      <p>{property.label}, {entry.material}, {record.isotope}</p>
    </div>
    <button class="button" type="button" onclick={onclose}>Close</button>
  </div>

  <p class="quiet">
    {authors}. {entry.source.title}{entry.source.journal ? `. ${entry.source.journal}` : ''}.
    {#if doi}<a href="https://doi.org/{doi}" rel="external">{doi}</a>{/if}
    {#if record.source.location}({record.source.location}){/if}
  </p>
  <p>
    <span class="tag {entry.status}">{entry.status}</span>
    <code>{entry.id}</code>
  </p>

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

  <RecordDetails {entry} snippet={difference !== 'added'} />

  <div class="actions">
    {#if forms}
      <a class="button" href={issueForm(repository, 'change-record.yml', `Change: ${entry.id}`, forms.change)} rel="external">
        Propose a change
      </a>
      <a class="button" href={issueForm(repository, 'new-record.yml', 'New record: ', forms.new)} rel="external">
        Add a record from this paper
      </a>
    {/if}
    {#if difference !== 'added'}
      <a class="button" href={siteFile(`records/${entry.file}/`)} rel="external">
        Record page{difference === 'changed' && main ? ` (release ${release})` : ''}
      </a>
    {/if}
    <a class="button" href="{repository}/blob/{ref}/data/records/{entry.file}.yaml" rel="external">YAML file</a>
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
  .difference {
    padding: 8px 12px;
    border-radius: 4px;
    background: var(--caution-wash);
  }
  .actions {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
  }
</style>
