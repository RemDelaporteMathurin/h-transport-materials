<script lang="ts">
  import '@fontsource-variable/source-sans-3';
  import '../app.css';
  import { page } from '$app/state';
  import { asset, resolve } from '$app/paths';
  import { setLucideProps } from '@lucide/svelte';
  import BookOpen from '@lucide/svelte/icons/book-open';
  import Code from '@lucide/svelte/icons/code';
  import Braces from '@lucide/svelte/icons/braces';
  import Database from '@lucide/svelte/icons/database';
  import Plus from '@lucide/svelte/icons/plus';
  import { siteFile } from '#lib/links.ts';
  import Search from '#lib/components/Search.svelte';
  import ThemeButton from '#lib/components/ThemeButton.svelte';
  import type { LayoutProps } from './$types';

  let { children, data }: LayoutProps = $props();
  // every icon of the site: the size of the text, lines as thin as the text's
  setLucideProps({ size: 16, strokeWidth: 1.8 });
</script>

<svelte:head>
  <link rel="icon" href={asset('favicon.svg')} />
</svelte:head>

<header>
  <a class="name" href={resolve('/')}>H-Transport Materials</a>
  <nav aria-label="Site">
    <a href={resolve('/')} aria-current={page.route.id === '/' ? 'page' : undefined}>Explorer</a>
    <a href={resolve('/statistics')} aria-current={page.route.id === '/statistics' ? 'page' : undefined}>Statistics</a>
    <a href={resolve('/help')} aria-current={page.route.id === '/help' ? 'page' : undefined}>Help</a>
    <a href={siteFile('docs/')} rel="external"><BookOpen />Documentation</a>
  </nav>
  <div class="end">
    <Search />
    <ThemeButton />
    <a class="button" href={resolve('/contribute')} aria-current={page.route.id === '/contribute' ? 'page' : undefined}><Plus />Contribute a record</a>
  </div>
</header>

<main>{@render children()}</main>

<footer>
  <span>
    {data.released ? 'Database release' : 'Development build'} <b>{data.version}</b> · dashboard {__DASHBOARD_VERSION__} · built
    from <code>{data.site}</code>
  </span>
  <span>
    <a href={siteFile('htm-data.json')} rel="external"><Database />Database as JSON</a> ·
    <a href={siteFile('schema/database.schema.json')} rel="external"><Braces />Schema</a> ·
    <a href={data.repository} rel="external"><Code />Source code</a>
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
    flex-wrap: wrap;
    gap: 8px;
    margin-left: auto;
  }
  @media (max-width: 640px) {
    .end {
      flex: 1 0 100%;
      margin-left: 0;
    }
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
