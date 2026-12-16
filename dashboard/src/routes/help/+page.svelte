<script lang="ts">
  import { siteFile } from '#lib/links.ts';
  import type { PageProps } from './$types';

  let { data }: PageProps = $props();
  const links = (html: string) => html.replaceAll('href="site:', `rel="external" href="${siteFile('')}`);
</script>

<svelte:head>
  <title>Help | H-Transport Materials</title>
  <meta name="description" content="How to read the records of H-Transport Materials, use the explorer and contribute." />
</svelte:head>

<div class="page">
  <nav aria-label="Questions">
    {#each data.groups as group (group.title)}
      <p>{group.title}</p>
      <ul>
        {#each group.questions as q (q.id)}<li><a href="#{q.id}">{q.title}</a></li>{/each}
      </ul>
    {/each}
  </nav>
  <article>
    <h1>Help</h1>
    {#each data.groups as group (group.title)}
      <h2>{group.title}</h2>
      {#each group.questions as q (q.id)}
        <section id={q.id}>
          <h3>{q.title}</h3>
          <!-- eslint-disable-next-line svelte/no-at-html-tags (help.md, in this repository) -->
          {@html links(q.answer)}
        </section>
      {/each}
    {/each}
    <p class="more">
      Another question? <a href="{data.repository}/issues" rel="external">Ask it on GitHub</a>.
    </p>
  </article>
</div>

<style>
  .page {
    display: grid;
    gap: 32px;
    padding: 24px var(--gutter) 0;
  }
  nav {
    font-size: 15px;
  }
  nav p {
    font-weight: 600;
  }
  nav ul {
    margin: 4px 0 16px;
    padding: 0;
    list-style: none;
  }
  nav li {
    padding: 3px 0;
    line-height: 1.3;
  }
  nav a {
    color: var(--ink-2);
    text-decoration: none;
  }
  nav a:hover {
    color: var(--accent);
    text-decoration: underline;
  }
  article {
    min-width: 0;
    max-width: 68ch;
    font-size: 17px;
    line-height: 1.55;
  }
  h1 {
    font-size: 28px;
    font-weight: 650;
    line-height: 1.2;
  }
  h2 {
    margin-top: 32px;
    padding-bottom: 6px;
    border-bottom: 1px solid var(--rule);
    font-size: 21px;
    font-weight: 650;
  }
  h3 {
    font-size: 17px;
    font-weight: 650;
  }
  section {
    margin: 12px -12px 0;
    padding: 8px 12px;
    border-radius: 4px;
    scroll-margin-top: 12px;
  }
  /* the question a link leads to */
  section:target {
    background: var(--accent-wash);
  }
  section :global(p) {
    margin-top: 6px;
  }
  section :global(ul) {
    margin: 6px 0 0;
    padding-left: 20px;
  }
  .more {
    margin-top: 28px;
  }
  @media (min-width: 960px) {
    .page {
      grid-template-columns: 290px minmax(0, 1fr);
      gap: 64px;
    }
    nav {
      position: sticky;
      top: 24px;
      align-self: start;
      max-height: calc(100vh - 48px);
      overflow-y: auto;
    }
  }
</style>
