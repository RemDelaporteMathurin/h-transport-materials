<script lang="ts">
  // A small "?" that leads to a question of the help page. What it is about
  // shows on hover and on keyboard focus (a title only showed on hover)
  import { Tooltip } from 'bits-ui';
  import { resolve } from '$app/paths';

  let { to, about }: { to: string; about: string } = $props();
</script>

<Tooltip.Provider delayDuration={300}>
  <Tooltip.Root>
    <Tooltip.Trigger>
      {#snippet child({ props })}
        <a {...props} type={undefined} class="help" href="{resolve('/help')}#{to}" aria-label="Help: {about}">?</a>
      {/snippet}
    </Tooltip.Trigger>
    <Tooltip.Portal>
      <Tooltip.Content class="help-tip" role="tooltip" sideOffset={6} collisionPadding={8}>Help: {about}</Tooltip.Content>
    </Tooltip.Portal>
  </Tooltip.Root>
</Tooltip.Provider>

<style>
  .help {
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
  .help:hover,
  .help[data-state='delayed-open'],
  .help[data-state='instant-open'] {
    border-color: var(--accent);
    color: var(--accent);
  }
  /* The tip is moved to the end of the page, out of this component's reach */
  :global(.help-tip) {
    z-index: 40;
    max-width: 260px;
    padding: 4px 8px;
    border: 1px solid var(--rule);
    border-radius: 4px;
    background: var(--raised);
    box-shadow: 0 4px 12px rgb(0 0 0 / 0.12);
    color: var(--ink);
    font-size: 13px;
  }
</style>
