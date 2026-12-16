<script lang="ts">
  import '@fontsource-variable/source-sans-3';
  import '../app.css';
  import { page } from '$app/state';
  import { asset, resolve } from '$app/paths';
  import { siteFile } from '#lib/links.ts';
  import ThemeButton from '#lib/components/ThemeButton.svelte';
  import type { LayoutProps } from './$types';

  let { children, data }: LayoutProps = $props();
</script>

<svelte:head>
  <link rel="icon" href={asset('favicon.svg')} />
  {#if __FOLDER__}
    <!-- a preview: search engines keep the main address -->
    <meta name="robots" content="noindex" />
  {/if}
</svelte:head>

<header>
  <a class="name" href={resolve('/')}>H-Transport Materials</a>
  <nav aria-label="Site">
    <a href={resolve('/')} aria-current={page.route.id === '/' ? 'page' : undefined}>Explorer</a>
    <a href={resolve('/help')} aria-current={page.route.id === '/help' ? 'page' : undefined}>Help</a>
    <a href={siteFile('docs/')} rel="external">Documentation</a>
  </nav>
  <div class="end">
    <ThemeButton />
    <a class="button" href="{data.repository}/issues/new?template=new-record.yml" rel="external">Contribute a record</a>
  </div>
</header>

{#if __FOLDER__}
  <p class="preview">
    Preview of the next dashboard. <a href={siteFile('')} rel="external">Go to the current one</a>
  </p>
{/if}

<main>{@render children()}</main>

<footer>
  <span>
    {data.released ? 'Database release' : 'Development build'} <b>{data.version}</b> · dashboard {__DASHBOARD_VERSION__} · built
    from <code>{data.site}</code>
  </span>
  <span>
    <a href={siteFile('htm-data.json')} rel="external">Database as JSON</a> ·
    <a href={siteFile('schema/database.schema.json')} rel="external">Schema</a> ·
    <a href={data.repository} rel="external">Source code</a>
  </span>
</footer>

<style>
  header {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px 28px;
    padding: 12px var(--gutter);
    border-bottom: 1px solid var(--rule);
  }
  .name {
    color: var(--ink);
    font-size: 19px;
    font-weight: 650;
    text-decoration: none;
  }
  nav {
    display: flex;
    gap: 20px;
  }
  nav a {
    padding: 4px 0;
    border-bottom: 2px solid transparent;
    color: var(--ink-2);
    text-decoration: none;
  }
  nav a:hover {
    color: var(--ink);
  }
  nav a[aria-current] {
    border-color: var(--accent);
    color: var(--ink);
  }
  .end {
    display: flex;
    gap: 8px;
    margin-left: auto;
  }
  @media (max-width: 640px) {
    .end {
      margin-left: 0;
    }
  }
  .preview {
    padding: 6px var(--gutter);
    background: var(--sunken);
    color: var(--ink-2);
    font-size: 15px;
  }
  footer {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    gap: 4px 24px;
    margin-top: 48px;
    padding: 16px var(--gutter) 24px;
    border-top: 1px solid var(--rule);
    color: var(--ink-2);
    font-size: 14px;
  }
</style>
