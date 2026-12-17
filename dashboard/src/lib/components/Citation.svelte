<script lang="ts">
  // The paper of a record, then its identifier
  import type { Entry } from '#lib/data/entries.ts';

  interface Props {
    entry: Entry;
    /** every author, rather than the first ones */
    all?: boolean;
  }
  let { entry, all = false }: Props = $props();
  const { source, record } = $derived(entry);
  const doi = $derived(record.source.doi ?? source.doi);
  const people = $derived((source.authors?.length ? source.authors : (source.editors ?? [])).map((p) => p.family));
  const authors = $derived(
    !all && people.length > 4 ? `${people.slice(0, 3).join(', ')} and ${people.length - 3} others` : people.join(', ')
  );
</script>

<p class="quiet">
  {authors}. {source.title}{source.journal ? `. ${source.journal}` : ''}.
  {#if doi}<a href="https://doi.org/{doi}" rel="external">{doi}</a>{/if}
  {#if record.source.location}({record.source.location}){/if}
</p>
<p><code>{entry.id}</code></p>
