<script lang="ts">
  // Downloads the records the explorer shows, as JSON or CSV
  import { DropdownMenu } from 'bits-ui';
  import ChevronDown from '@lucide/svelte/icons/chevron-down';
  import Download from '@lucide/svelte/icons/download';
  import FileBraces from '@lucide/svelte/icons/file-braces';
  import FileSpreadsheet from '@lucide/svelte/icons/file-spreadsheet';
  import { resolve } from '$app/paths';
  import type { Entry } from '#lib/data/entries.ts';
  import { loadDatabase, loadMain } from '#lib/data/load.ts';
  import { fileName, selectionCsv, selectionJson, type Selection } from '#lib/export.ts';

  interface Props {
    shown: Entry[];
    property: string;
    /** the main branch is shown, rather than the release */
    main: boolean;
    /** the release shown */
    version: string;
    /** the record has a page: the release holds it */
    hasPage: (e: Entry) => boolean;
  }
  let { shown, property, main, version, hasPage }: Props = $props();
  let failed = $state(false);

  function save(text: string, name: string, type: string) {
    const url = URL.createObjectURL(new Blob([text], { type }));
    const a = document.createElement('a');
    a.href = url;
    a.download = name;
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  async function download(kind: 'json' | 'csv') {
    failed = false;
    const selection: Selection = { view: location.href, version: main ? 'main' : version };
    const materials = [...new Set(shown.map((e) => e.record.material))].sort();
    const name = fileName(property, materials, selection.version, kind);
    if (kind === 'csv') {
      const page = (e: Entry) =>
        hasPage(e) ? new URL(`${resolve('/records/[id]', { id: e.file })}/`, location.href).href : '';
      save(selectionCsv(shown, selection, page), name, 'text/csv');
      return;
    }
    try {
      const db = await (main ? loadMain() : loadDatabase());
      save(selectionJson(db, shown, selection), name, 'application/json');
    } catch {
      failed = true;
    }
  }
</script>

<DropdownMenu.Root>
  <DropdownMenu.Trigger class="link export-trigger" disabled={!shown.length}>
    <Download />Download these records<ChevronDown />
  </DropdownMenu.Trigger>
  <DropdownMenu.Portal>
    <DropdownMenu.Content class="menu-panel" sideOffset={4} align="end" collisionPadding={8} loop>
      <DropdownMenu.Item class="menu-option" onSelect={() => download('json')}>
        <FileBraces />JSON<span>records, sources, materials, data points</span>
      </DropdownMenu.Item>
      <DropdownMenu.Item class="menu-option" onSelect={() => download('csv')}>
        <FileSpreadsheet />CSV<span>one row per record</span>
      </DropdownMenu.Item>
    </DropdownMenu.Content>
  </DropdownMenu.Portal>
</DropdownMenu.Root>
{#if failed}<span class="quiet" role="alert">The database could not be loaded. Try again later.</span>{/if}

<style>
  :global(.export-trigger) {
    font-size: 15px;
  }
</style>
