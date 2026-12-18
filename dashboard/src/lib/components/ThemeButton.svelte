<script lang="ts">
  import { onMount } from 'svelte';
  import Moon from '@lucide/svelte/icons/moon';
  import Sun from '@lucide/svelte/icons/sun';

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
  {#if dark}<Sun size={18} />{:else}<Moon size={18} />{/if}
</button>

<style>
  .button {
    justify-content: center;
    width: 36px;
    padding: 0;
  }
</style>
