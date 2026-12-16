<script lang="ts">
  import { onMount } from 'svelte';

  let dark = $state(false);
  const label = $derived(dark ? 'Light mode' : 'Dark mode');

  onMount(() => {
    const system = matchMedia('(prefers-color-scheme: dark)');
    const read = () => {
      const chosen = document.documentElement.dataset.theme;
      dark = chosen ? chosen === 'dark' : system.matches;
    };
    read();
    system.addEventListener('change', read);
    return () => system.removeEventListener('change', read);
  });

  function toggle() {
    dark = !dark;
    const theme = dark ? 'dark' : 'light';
    document.documentElement.dataset.theme = theme;
    try {
      localStorage.setItem('htm-theme', theme);
    } catch {
      // private browsing: the choice lasts as long as the page
    }
  }
</script>

<!-- shows what a click gives: a sun in dark mode, a moon in light mode -->
<button class="button" type="button" onclick={toggle} aria-label={label} title={label}>
  <svg viewBox="0 0 20 20" width="18" height="18" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">
    {#if dark}
      <circle cx="10" cy="10" r="3.6" />
      <path d="M10 1.8v2M10 16.2v2M1.8 10h2M16.2 10h2M4.2 4.2l1.4 1.4M14.4 14.4l1.4 1.4M4.2 15.8l1.4-1.4M14.4 5.6l1.4-1.4" />
    {:else}
      <path d="M16.8 11.9A7.2 7.2 0 0 1 8.1 3.2a7.2 7.2 0 1 0 8.7 8.7z" />
    {/if}
  </svg>
</button>

<style>
  .button {
    justify-content: center;
    width: 36px;
    padding: 0;
  }
</style>
