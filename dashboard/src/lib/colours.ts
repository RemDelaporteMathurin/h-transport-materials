/** Colour means the material: eight hues, whose order keeps neighbours apart
 * for colour-blind readers (--series-1 to --series-8 in app.css). Further
 * materials are grey and told apart by hovering and by the table. */
export const SLOTS = 8;

/** Gives each material a slot (1 to 8, or 0 for grey). A material keeps its
 * slot while others are added or removed, so a curve never changes colour. */
export function assignSlots(materials: string[], previous: Map<string, number> = new Map()): Map<string, number> {
  const slots = new Map<string, number>();
  for (const m of materials) {
    const kept = previous.get(m);
    if (kept) slots.set(m, kept);
  }
  const used = new Set(slots.values());
  for (const m of materials) {
    if (slots.has(m)) continue;
    let slot = 1;
    while (used.has(slot)) slot++;
    slots.set(m, slot <= SLOTS ? slot : 0);
    if (slot <= SLOTS) used.add(slot);
  }
  return slots;
}

/** Line style means the isotope */
export const DASHES = { H: 'solid', D: 'dash', T: 'dot' } as const;
