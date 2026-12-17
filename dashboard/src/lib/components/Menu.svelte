<script lang="ts">
  import type { Snippet } from 'svelte';

  interface Props {
    label: string;
    /** number of choices made in the menu, shown on its button */
    count?: number;
    /** the menu holds a choice, for those that do not count them */
    active?: boolean;
    children: Snippet;
  }
  let { label, count = 0, active = count > 0, children }: Props = $props();
  let open = $state(false);
  let root: HTMLDivElement;
  let button: HTMLButtonElement;

  function outside(event: Event) {
    if (open && !root.contains(event.target as Node)) open = false;
  }
  /** Moves the panel left when it would leave the window */
  function keepInside(panel: HTMLElement) {
    const over = panel.getBoundingClientRect().right + 8 - document.documentElement.clientWidth;
    if (over > 0) panel.style.left = `${-over}px`;
  }
  function key(event: KeyboardEvent) {
    if (event.key !== 'Escape' || !open) return;
    event.stopPropagation();
    open = false;
    button.focus();
  }
</script>

<svelte:document onpointerdown={outside} onfocusin={outside} />

<!-- svelte-ignore a11y_no_static_element_interactions (only catches Escape from the controls inside) -->
<div class="menu" bind:this={root} onkeydown={key}>
  <button class="button" class:active type="button" aria-expanded={open} bind:this={button} onclick={() => (open = !open)}>
    {label}
    {#if count}<b>{count}</b>{/if}
    <svg viewBox="0 0 10 6" width="10" height="6" aria-hidden="true">
      <path d="M1 1l4 4 4-4" fill="none" stroke="currentColor" stroke-width="1.5" />
    </svg>
  </button>
  {#if open}<div class="panel" {@attach keepInside}>{@render children()}</div>{/if}
</div>

<style>
  .menu {
    position: relative;
  }
  .button.active {
    border-color: var(--accent);
  }
  b {
    color: var(--accent);
  }
  .panel {
    position: absolute;
    z-index: 20;
    top: calc(100% + 4px);
    left: 0;
    min-width: 240px;
    max-height: min(60vh, 420px);
    overflow-y: auto;
    padding: 6px 0;
    border: 1px solid var(--rule);
    border-radius: 4px;
    background: var(--raised);
    box-shadow: 0 6px 20px rgb(0 0 0 / 0.12);
  }
</style>
