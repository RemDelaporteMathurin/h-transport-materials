<script lang="ts">
  // A small "?" that leads to a question of the help page
  import { resolve } from '$app/paths';

  let { to, about }: { to: string; about: string } = $props();
</script>

<a href="{resolve('/help')}#{to}" aria-label="Help: {about}" title={about}>?</a>

<style>
  a {
    display: inline-flex;
    flex: none;
    align-items: center;
    justify-content: center;
    width: 18px;
    height: 18px;
    border: 1px solid var(--rule);
    border-radius: 50%;
    color: var(--ink-2);
    font-size: 12px;
    font-weight: 600;
    line-height: 1;
    text-decoration: none;
  }
  a:hover {
    border-color: var(--accent);
    color: var(--accent);
  }
</style>
