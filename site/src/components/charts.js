import * as Plot from "npm:@observablehq/plot";
import * as d3 from "npm:d3";

// Fixed category orders: a category keeps its position and color whatever is filtered.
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

// Dimensions that can split the release chart (all have <= 4 categories).
export const BREAKDOWNS = new Map([
  ["Color", "color"],
  ["Gender", "gender"],
  ["Move type", "move_type"],
  ["Solo / Duo / Harmonized", "kind"],
  ["Damage type", "damage_type"],
  ["Range", "range"]
]);

// Game colors (Colorless is deliberately neutral) and the validated categorical slots,
// each with steps chosen for the light and the dark surface.
const GAME = {
  light: ["#e34948", "#2a78d6", "#008300", "#8a8984"],
  dark: ["#e66767", "#3987e5", "#0ca30c", "#8a8984"]
};
const SLOTS = {
  light: ["#2a78d6", "#eb6834", "#1baf7a", "#eda100"],
  dark: ["#3987e5", "#d95926", "#199e70", "#c98500"]
};
const SEQUENTIAL = {light: ["#cde2fb", "#104281"], dark: ["#184f95", "#cde2fb"]};

export function palette(dim, dark) {
  const mode = dark ? "dark" : "light";
  return (dim === "color" ? GAME : SLOTS)[mode].slice(0, ORDER[dim].length);
}

export const accent = (dark) => SLOTS[dark ? "dark" : "light"][0];

const fmtInt = d3.format(",d");
const fmtPct = d3.format(".0%");
const versionKey = (d) => d.version_major * 100 + d.version_minor;

/** Hero rows -> weighted items for counting heroes or characters. */
export function units(heroes, dim, unit) {
  if (unit === "Characters" && dim === "gender") {
    return heroes.flatMap((d) => d.genders.map((g) => ({...d, cat: g, w: 1})));
  }
  return heroes.map((d) => ({...d, cat: dim === "sources" ? null : d[dim], w: unit === "Characters" ? d.n_characters : 1}));
}

/** Stacked releases per (major) version, split by one dimension. */
export function releasesChart(heroes, {dim, unit, share, grain, dark, width}) {
  const key = grain === "Major version" ? (d) => d.version_major : versionKey;
  const label = grain === "Major version" ? (k) => `Ver. ${k}` : (k) => `${Math.floor(k / 100)}.${k % 100}`;
  const items = units(heroes, dim, unit);
  const totals = d3.rollup(items, (v) => d3.sum(v, (d) => d.w), key);
  const rows = d3
    .rollups(items, (v) => d3.sum(v, (d) => d.w), key, (d) => d.cat)
    .flatMap(([x, cats]) => cats.map(([cat, count]) => ({x, cat, count, share: count / totals.get(x)})));
  const domain = [...totals.keys()].sort(d3.ascending);
  const cats = ORDER[dim].filter((c) => rows.some((r) => r.cat === c));
  const colors = palette(dim, dark);
  const unitLabel = unit === "Characters" ? "Characters" : "Heroes";

  // Cap column width at 24px; the rest of the band stays empty.
  const plotWidth = width - 50 - 10;
  const band = (plotWidth / Math.max(domain.length, 1)) * 0.85;
  const inset = Math.max(0.5, (band - 24) / 2);

  return Plot.plot({
    width,
    height: 300,
    marginLeft: 50,
    marginRight: 10,
    x: {
      type: "band",
      domain,
      label: null,
      tickFormat: label,
      ticks: grain === "Major version" ? undefined : domain.filter((k) => k % 100 === 0),
      tickSize: 0,
      padding: 0.15
    },
    y: {
      grid: true,
      label: share ? `Share of ${unitLabel.toLowerCase()} (%)` : `${unitLabel} released`,
      percent: share,
      tickFormat: share ? undefined : fmtInt
    },
    color: {domain: ORDER[dim], range: colors, legend: true},
    marks: [
      Plot.barY(rows, {
        x: "x",
        y: share ? "share" : "count",
        fill: "cat",
        order: cats,
        insetLeft: inset,
        insetRight: inset,
        // 2px surface gap between stacked segments.
        stroke: "var(--theme-background-alt)",
        strokeWidth: 2,
        channels: {
          Version: {value: (d) => label(d.x), label: "Version"},
          [unitLabel]: "count",
          Share: "share"
        },
        tip: {
          format: {x: false, y: false, fill: true, Version: true, [unitLabel]: fmtInt, Share: fmtPct}
        }
      }),
      Plot.ruleY([0], {stroke: "var(--theme-foreground-faint)"})
    ]
  });
}

/**
 * Horizontal bar chart of one dimension, with click-to-filter.
 * `rows`: [{cat, count}] for every category in the dimension's order.
 */
export function breakdownChart(rows, {dim, selected, onToggle, dark, width, unitLabel}) {
  const domain = rows.map((d) => d.cat);
  const total = d3.sum(rows, (d) => d.count);
  const active = selected.length > 0;
  const isSelected = (d) => !active || selected.includes(d.cat);
  const longest = d3.max(domain, (c) => c.length) ?? 5;
  const marginLeft = Math.min(150, 12 + longest * 6.8);
  const maxCount = d3.max(rows, (d) => d.count) || 1;

  const plot = Plot.plot({
    width,
    height: domain.length * 26 + 8,
    marginTop: 4,
    marginBottom: 4,
    marginLeft,
    marginRight: 52,
    x: {axis: null, domain: [0, maxCount]},
    y: {domain, label: null, tickSize: 0, padding: 0.25},
    color: dim === "color" ? {domain: ORDER.color, range: palette("color", dark)} : undefined,
    opacity: {type: "identity"},
    marks: [
      Plot.barX(rows, {
        y: "cat",
        x: "count",
        fill: dim === "color" ? "cat" : accent(dark),
        fillOpacity: (d) => (isSelected(d) ? 1 : 0.3),
        rx: 4,
        insetLeft: 0
      }),
      // Every bar's value at its tip (bars -> value at the tip).
      Plot.text(rows, {
        y: "cat",
        x: "count",
        text: (d) => fmtInt(d.count),
        dx: 6,
        textAnchor: "start",
        fill: "var(--theme-foreground)",
        fillOpacity: (d) => (isSelected(d) ? 1 : 0.5)
      }),
      Plot.tip(
        rows,
        Plot.pointerY({
          y: "cat",
          x: "count",
          title: (d) =>
            `${d.cat}\n${fmtInt(d.count)} ${unitLabel.toLowerCase()} · ${fmtPct(total ? d.count / total : 0)}\n` +
            (selected.includes(d.cat) ? "Click to remove filter" : "Click to filter")
        })
      )
    ]
  });
  plot.style.cursor = "pointer";
  plot.addEventListener("click", () => {
    if (plot.value) onToggle(plot.value.cat);
  });
  return plot;
}

/** Weapon × move type heatmap. */
export function heatmap(heroes, {dark, width, unit}) {
  const w = (d) => (unit === "Characters" ? d.n_characters : 1);
  const counts = d3.rollup(heroes, (v) => d3.sum(v, w), (d) => d.weapon, (d) => d.move_type);
  const rows = ORDER.weapon.flatMap((weapon) =>
    ORDER.move_type.map((move) => ({weapon, move, count: counts.get(weapon)?.get(move) ?? 0}))
  );
  const max = d3.max(rows, (d) => d.count) || 1;
  // Label ink by fill luminance: light fills get dark text, dark fills get white.
  const darkFill = (d) => (dark ? d.count / max < 0.6 : d.count / max > 0.5);
  return Plot.plot({
    width,
    height: ORDER.weapon.length * 30 + 40,
    marginLeft: 115,
    marginTop: 30,
    x: {domain: ORDER.move_type, axis: "top", label: null, tickSize: 0},
    y: {domain: ORDER.weapon, label: null, tickSize: 0},
    color: {type: "linear", range: SEQUENTIAL[dark ? "dark" : "light"], domain: [0, max], legend: true, label: unit},
    marks: [
      Plot.cell(rows, {
        x: "move",
        y: "weapon",
        fill: "count",
        inset: 1,
        rx: 4,
        tip: {format: {fill: false}},
        channels: {[unit]: "count"}
      }),
      // Two passes with constant colors (a fill channel would go through the color scale).
      ...[
        [rows.filter(darkFill), "#ffffff"],
        [rows.filter((d) => !darkFill(d)), "#0b0b0b"]
      ].map(([data, fill]) =>
        Plot.text(data, {
          x: "move",
          y: "weapon",
          text: (d) => (d.count ? fmtInt(d.count) : ""),
          fill,
          pointerEvents: "none"
        })
      )
    ]
  });
}
