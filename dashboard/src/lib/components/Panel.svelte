<script lang="ts">
  // A button opening a panel of controls (the publication years). The focus
  // goes into the panel and stays there until Escape, which closes it and
  // gives the focus back to the button, or a click outside
  import { Popover } from 'bits-ui';
  import type { Snippet } from 'svelte';

  interface Props {
    label: string;
    /** the panel holds a choice */
    active?: boolean;
    children: Snippet;
  }
  let { label, active = false, children }: Props = $props();
</script>

<Popover.Root>
  <Popover.Trigger class="button panel-trigger{active ? ' active' : ''}">
    {label}
    <svg viewBox="0 0 10 6" width="10" height="6" aria-hidden="true">
      <path d="M1 1l4 4 4-4" fill="none" stroke="currentColor" stroke-width="1.5" />
    </svg>
  </Popover.Trigger>
  <Popover.Portal>
    <Popover.Content class="popover-panel" sideOffset={4} align="start" collisionPadding={8}>
      {@render children()}
    </Popover.Content>
  </Popover.Portal>
</Popover.Root>

<style>
  :global(.panel-trigger.active) {
    border-color: var(--accent);
  }
  /* The panel is moved to the end of the page, out of this component's reach */
  :global(.popover-panel) {
    z-index: 20;
    padding: 6px 0;
    border: 1px solid var(--rule);
    border-radius: 4px;
    background: var(--raised);
    box-shadow: 0 6px 20px rgb(0 0 0 / 0.12);
  }
</style>
