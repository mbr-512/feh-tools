// Preferred category orders: a category keeps its position and color whatever is filtered.
// Values the wiki adds later are appended by extendOrder(), so they still get filters and
// chart entries; list them here only to give them a better position.
export const ORDER = {
  color: ["Red", "Blue", "Green", "Colorless"],
  move_type: ["Infantry", "Armored", "Cavalry", "Flying"],
  gender: ["Female", "Male", "Mixed", "Other"],
  kind: ["Solo", "Duo", "Harmonized"],
  damage_type: ["Physical", "Magical"],
  range: ["Melee", "Ranged"],
  weapon: [
    "Sword", "Lance", "Axe", "Red Tome", "Blue Tome", "Green Tome", "Colorless Tome",
    "Bow", "Dagger", "Staff", "Dragonstone", "Beast"
  ],
  rarity: ["5★", "4–5★", "4★ SR", "4★", "3–5★", "3–4★", "2–5★"],
  hero_type: [
    "Standard", "Legendary", "Mythic", "Duo", "Harmonized", "Ascended", "Rearmed",
    "Attuned", "Emblem", "Aided", "Entwined", "Chosen", "Vista"
  ],
  sources: [
    "General pool", "General pool (5★)", "4★ Special Rate", "Special",
    "Grand Hero Battle", "Tempest Trials", "Choose Your Legends", "Story"
  ]
};

/** Append values found in the data but missing from ORDER (sorted, after the known ones). Returns ORDER. */
export function extendOrder(heroes) {
  for (const [dim, known] of Object.entries(ORDER)) {
    const seen = new Set(heroes.flatMap((d) => (Array.isArray(d[dim]) ? d[dim] : [d[dim]])));
    seen.delete(null);
    seen.delete(undefined);
    const extra = [...seen].filter((v) => !known.includes(v)).sort((a, b) => String(a).localeCompare(String(b)));
    known.push(...extra);
  }
  return ORDER;
}
