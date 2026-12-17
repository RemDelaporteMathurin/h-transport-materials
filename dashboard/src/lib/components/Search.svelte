<script lang="ts">
  // The search of the header: the records of the whole database, whatever the
  // filters of the explorer
  import { tick } from 'svelte';
  import { resolve } from '$app/paths';
  import { entries } from '#lib/data/entries.ts';
  import { loadDatabase, loadMain, loadSite } from '#lib/data/load.ts';
  import type { SiteData } from '#lib/data/types.ts';
  import { everything, format } from '#lib/filters.ts';
  import { search, searchable, words, type Piece, type Result, type Searchable } from '#lib/search.ts';

  const FIRST = 20;

  let question = $state('');
  let open = $state(false);
  let failed = $state(false);
  let all = $state(false);
  let data = $state.raw<{ main: boolean; site: SiteData; records: Searchable[] } | null>(null);
  let root: HTMLFormElement;
  let input: HTMLInputElement;

  const asked = $derived(words(question).length > 0);
  const results = $derived(data && asked ? search(data.records, question) : []);
  const listed = $derived(all ? results : results.slice(0, FIRST));
  const place = $derived(!data?.site.dev ? 'this build' : data.main ? 'main' : `release ${data.site.shown.version}`);

  /** Loads the database the reader is looking at, the first time it is needed */
  async function start() {
    open = true;
    const asksMain = new URLSearchParams(location.search).get('db') === 'main';
    if (data && data.main === (asksMain && !!data.site.dev)) return;
    failed = false;
    try {
      const site = await loadSite();
      const main = asksMain && !!site.dev;
      const db = await (main ? loadMain() : loadDatabase());
      data = { main, site, records: searchable(entries(db, site), db.materials, site) };
    } catch {
      failed = true;
    }
  }

  /** The record in the explorer, among those of its material */
  function address({ entry: { id, record } }: Result): string {
    const { site, main } = data!;
    const filters = everything(record.property, site.properties);
    return format({ ...filters, law: record.law ?? null, materials: [record.material], main, record: id }, site.properties);
  }

  const links = () => [...root.querySelectorAll<HTMLElement>('.results a, .results button')];

  function key(event: KeyboardEvent) {
    if (event.key === 'Escape' && open) {
      event.stopPropagation(); // the explorer would close its record
      event.preventDefault(); // the browser would empty the field
      input.focus();
      open = false;
    } else if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
      const list = links();
      if (!open || !list.length) return;
      event.preventDefault();
      const next = list.indexOf(document.activeElement as HTMLElement) + (event.key === 'ArrowDown' ? 1 : -1);
      if (next < 0) input.focus();
      else list[Math.min(next, list.length - 1)]!.focus();
    }
  }
  /** "/" goes to the search, from anywhere but another field */
  function shortcut(event: KeyboardEvent) {
    if (event.key !== '/' || event.ctrlKey || event.metaKey || event.altKey) return;
    if ((event.target as HTMLElement).closest('input, select, textarea, [contenteditable]')) return;
    event.preventDefault();
    input.focus();
    input.select();
  }
  function outside(event: Event) {
    if (open && !root.contains(event.target as Node)) open = false;
  }
  function submit(event: SubmitEvent) {
    event.preventDefault();
    links()[0]?.click();
  }
  async function showAll() {
    all = true;
    await tick();
    links()[FIRST]?.focus();
  }
</script>

<svelte:window onkeydown={shortcut} />
<svelte:document onpointerdown={outside} onfocusin={outside} />

{#snippet marked(pieces: Piece[])}
  {#each pieces as [text, found]}{#if found}<mark>{text}</mark>{:else}{text}{/if}{/each}
{/snippet}

<!-- svelte-ignore a11y_no_noninteractive_element_interactions (moves between the field and the results) -->
<form role="search" bind:this={root} onkeydown={key} onsubmit={submit}>
  <svg viewBox="0 0 20 20" width="16" height="16" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round">
    <circle cx="8.5" cy="8.5" r="5.2" />
    <path d="M12.5 12.5l4.2 4.2" />
  </svg>
  <input
    type="search"
    aria-label="Search the records"
    placeholder="Search the records"
    autocomplete="off"
    spellcheck="false"
    bind:this={input}
    bind:value={question}
    onfocus={start}
    oninput={() => {
      all = false;
      void start();
    }}
  />
  {#if open && asked}
    <div class="results">
      <p class="count" role="status">
        {#if failed}
          The database could not be loaded. Try again later.
        {:else if !data}
          Loading the database…
        {:else}
          {results.length || 'No'} {results.length === 1 ? 'record' : 'records'} in {place}
        {/if}
      </p>
      {#if data && !failed}
        {#if !results.length}
          <p class="none">Every word has to be in the record. Try fewer words, or only their beginning.</p>
        {/if}
        <ul>
          {#each listed as r (r.entry.id)}
            <li>
              <a href={`${resolve('/')}${address(r)}`} onclick={() => (open = false)}>
                <span class="head">
                  <b>{@render marked(r.label)}</b>
                  <span>{r.property}, {r.entry.material}, {r.entry.record.isotope}</span>
                </span>
                <span class="title">{@render marked(r.title)}</span>
                {#if r.twin}<span class="passage"><code>{r.entry.id}</code></span>{/if}
                {#each r.passages as p}
                  <span class="passage">{p.name}: {@render marked(p.pieces)}</span>
                {/each}
              </a>
            </li>
          {/each}
        </ul>
        {#if listed.length < results.length}
          <button class="link" type="button" onclick={showAll}>Show all {results.length} records</button>
        {/if}
      {/if}
    </div>
  {/if}
</form>

<style>
  form {
    position: relative;
    width: 260px;
  }
  svg {
    position: absolute;
    top: 9px;
    left: 10px;
    color: var(--ink-2);
    pointer-events: none;
  }
  input {
    width: 100%;
    height: 34px;
    padding: 4px 8px 4px 34px;
    border: 1px solid var(--rule);
    border-radius: 4px;
    background: var(--page);
    font-size: 15px;
  }
  input::placeholder {
    color: var(--ink-2);
    opacity: 1;
  }
  .results {
    position: absolute;
    z-index: 30;
    top: calc(100% + 4px);
    right: 0;
    width: min(600px, 100vw - 2 * var(--gutter));
    max-height: min(75vh, 640px);
    overflow-y: auto;
    border: 1px solid var(--rule);
    border-radius: 4px;
    background: var(--raised);
    box-shadow: 0 6px 20px rgb(0 0 0 / 0.12);
    font-size: 15px;
  }
  .count,
  .none {
    padding: 8px 14px;
    color: var(--ink-2);
    font-size: 14px;
  }
  .none {
    padding-top: 0;
  }
  ul {
    margin: 0;
    padding: 0;
    list-style: none;
  }
  li {
    border-top: 1px solid var(--rule-2);
  }
  a {
    display: block;
    padding: 8px 14px;
    color: var(--ink);
    text-decoration: none;
  }
  a:hover,
  a:focus-visible {
    background: var(--accent-wash);
  }
  a:focus-visible {
    outline-offset: -2px;
  }
  a span {
    display: block;
  }
  .head {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    gap: 0 16px;
  }
  b {
    font-weight: 600;
  }
  .title,
  .passage {
    color: var(--ink-2);
    font-size: 14px;
    line-height: 1.35;
    overflow-wrap: anywhere;
  }
  .passage {
    margin-top: 2px;
  }
  mark {
    background: none;
    color: var(--ink);
    font-weight: 650;
    text-decoration: underline;
    text-decoration-color: var(--accent);
    text-decoration-thickness: 2px;
    text-underline-offset: 2px;
  }
  .results .link {
    display: block;
    width: 100%;
    padding: 10px 14px;
    border-top: 1px solid var(--rule-2);
    text-align: left;
  }
  @media (max-width: 640px) {
    form {
      flex: 1 0 100%;
      order: -1;
    }
    .results {
      width: 100%;
    }
  }
</style>
