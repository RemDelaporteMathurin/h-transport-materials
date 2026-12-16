<script lang="ts">
  // Which database is shown: the latest release, or the main branch
  import type { Explorer } from '#lib/explorer.svelte.ts';
  import HelpLink from './HelpLink.svelte';

  let { explorer }: { explorer: Explorer } = $props();
  const { dev, shown } = $derived(explorer.site);
  const main = $derived(explorer.filters.main);
  const changes = $derived(
    dev
      ? [
          [dev.added.length, 'added'],
          [dev.changed.length, 'changed'],
          [dev.removed.length, 'removed']
        ]
          .filter(([n]) => n)
          .map((c) => c.join(' '))
          .join(', ')
      : ''
  );
</script>

{#if dev}
  <div class="bar" class:main aria-live="polite">
    {#if explorer.loading}
      Loading the main branch…
    {:else if main}
      <span>
        <b>Not released.</b> This is the main branch ({changes || 'no change'} since release {shown.version}). Values may
        still change: cite a release.
      </span>
      <button class="link" type="button" onclick={() => explorer.showMain(false)}>Show release {shown.version}</button>
    {:else}
      <span>Release <b>{shown.version}</b>{changes ? `. On main since then: ${changes}.` : ', identical to main.'}</span>
      {#if changes}<button class="link" type="button" onclick={() => explorer.showMain(true)}>Show main</button>{/if}
    {/if}
    <HelpLink to="main" about="a release or main" />
    {#if explorer.mainError}
      <span role="alert">The main branch could not be loaded. Try again later.</span>
    {/if}
  </div>
{:else}
  <div class="bar main">Development build <code>{shown.version}</code>, not a release.</div>
{/if}

<style>
  .bar {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 2px 12px;
    padding: 8px var(--gutter);
    color: var(--ink-2);
    font-size: 15px;
  }
  .bar b {
    color: var(--ink);
    font-weight: 600;
  }
  .bar.main {
    background: var(--caution-wash);
    color: var(--ink);
  }
</style>
