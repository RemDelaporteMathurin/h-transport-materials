<script lang="ts">
  // The issue forms that start from a record
  import { resolve } from '$app/paths';
  import FilePlus from '@lucide/svelte/icons/file-plus';
  import Pencil from '@lucide/svelte/icons/pencil';
  import { fromSamePaper, issueForm, type Prefill } from '#lib/contribute.ts';
  import type { Entry } from '#lib/data/entries.ts';

  let { entry, repository, forms }: { entry: Entry; repository: string; forms: Prefill[string] | undefined } = $props();
</script>

{#if forms}
  <a class="button" href={issueForm(repository, 'change-record.yml', `Change: ${entry.id}`, forms.change)} rel="external">
    <Pencil />Propose a change
  </a>
  <a class="button" href="{resolve('/contribute')}{fromSamePaper(entry)}"><FilePlus />Add a record from this paper</a>
{/if}
