<script lang="ts">
  import { DropdownMenu } from 'bits-ui';

  interface Props {
    /** the material group, the label of the button */
    group: string;
    members: { id: string; name: string; n: number }[];
    selected: string[];
    ontoggle: (id: string) => void;
  }
  let { group, members, selected, ontoggle }: Props = $props();
  const chosen = $derived(members.filter((m) => selected.includes(m.id)).length);
</script>

<!-- A menu of check boxes: arrow keys move, typing a letter jumps to a
material, Space or Enter toggles it and leaves the menu open, Escape closes it
and gives the focus back to its button -->
<DropdownMenu.Root>
  <DropdownMenu.Trigger class="button material-trigger{chosen ? ' active' : ''}">
    {group}
    {#if chosen}<b>{chosen}</b>{/if}
    <svg viewBox="0 0 10 6" width="10" height="6" aria-hidden="true">
      <path d="M1 1l4 4 4-4" fill="none" stroke="currentColor" stroke-width="1.5" />
    </svg>
  </DropdownMenu.Trigger>
  <DropdownMenu.Portal>
    <DropdownMenu.Content class="material-menu" sideOffset={4} align="start" collisionPadding={8} loop>
      {#each members as m (m.id)}
        <DropdownMenu.CheckboxItem
          class="material-option{m.n ? '' : ' quiet'}"
          checked={selected.includes(m.id)}
          onCheckedChange={() => ontoggle(m.id)}
          closeOnSelect={false}
          textValue={m.name}
        >
          {#snippet children({ checked })}
            <svg class="box" class:checked viewBox="0 0 14 14" width="14" height="14" aria-hidden="true">
              <rect x="0.75" y="0.75" width="12.5" height="12.5" rx="2.5" />
              {#if checked}<path d="M3.5 7.2l2.4 2.4 4.6-5" />{/if}
            </svg>
            {m.name}<span>{m.n}</span>
          {/snippet}
        </DropdownMenu.CheckboxItem>
      {/each}
    </DropdownMenu.Content>
  </DropdownMenu.Portal>
</DropdownMenu.Root>

<style>
  :global(.material-trigger.active) {
    border-color: var(--accent);
  }
  b {
    color: var(--accent);
  }
  /* The menu is moved to the end of the page, out of this component's reach */
  :global(.material-menu) {
    z-index: 20;
    min-width: 240px;
    max-height: min(60vh, 420px);
    overflow-y: auto;
    padding: 6px 0;
    border: 1px solid var(--rule);
    border-radius: 4px;
    background: var(--raised);
    box-shadow: 0 6px 20px rgb(0 0 0 / 0.12);
    outline: none;
  }
  :global(.material-option) {
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 5px 14px;
    cursor: pointer;
    outline: none;
  }
  :global(.material-option[data-highlighted]) {
    background: var(--sunken);
  }
  :global(.material-option:focus-visible) {
    box-shadow: inset 0 0 0 2px var(--accent);
  }
  :global(.material-option span) {
    margin-left: auto;
    padding-left: 24px;
    color: var(--ink-2);
    font-variant-numeric: tabular-nums;
  }
  .box {
    flex: none;
    fill: var(--page);
    stroke: var(--ink-2);
    stroke-width: 1.5;
  }
  .box.checked {
    fill: var(--accent);
    stroke: var(--accent);
  }
  .box path {
    fill: none;
    stroke: var(--page);
    stroke-width: 1.8;
    stroke-linecap: round;
    stroke-linejoin: round;
  }
</style>
