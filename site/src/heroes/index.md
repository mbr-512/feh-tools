---
title: FEH Heroes
---

<style>
:root { --serif: var(--sans-serif); }
.intro h1 { margin-bottom: 0.25rem; }
.intro .crumb { margin-bottom: 0.25rem; font-size: 13px; }
.intro p { margin-top: 0; color: var(--theme-foreground-muted); max-width: none; }
.filters { display: flex; flex-direction: column; gap: 0.5rem; }
.filter-row { display: flex; flex-wrap: wrap; align-items: center; gap: 0.25rem 1.5rem; }
.filter-row form, .chart-options form { width: auto; margin: 0; --label-width: auto; --input-width: auto; }
.filter-row form > label, .chart-options form > label { margin-right: 0.6rem; font-weight: 600; }
.filter-row .hint { color: var(--theme-foreground-muted); font-size: 13px; }
.chart-options { display: flex; flex-wrap: wrap; gap: 0.25rem 1.5rem; margin-bottom: 0.5rem; }
.card h2 { margin-bottom: 0.5rem; }
.card details { margin-top: 0.5rem; font-size: 13px; }
.card details summary { cursor: pointer; color: var(--theme-foreground-muted); }
.kpi .big { font-weight: 600; }
.kpi .sub { color: var(--theme-foreground-muted); font-size: 13px; }
.empty { color: var(--theme-foreground-muted); padding: 2rem 0; text-align: center; }
</style>

```js
import {extendOrder, BREAKDOWNS, releasesChart, breakdownChart, heatmap, units} from "../components/charts.js";

const heroes = FileAttachment("../data/heroes.json").json();
const meta = FileAttachment("../data/meta.json").json();
```

```js
// Category lists: the preferred order plus any value the wiki added since (see order.js).
// Everything below uses `order`, so it runs after the lists are extended.
const order = extendOrder(heroes);
const vkey = (d) => d.version_major * 100 + d.version_minor;
const versions = d3.sort(d3.groups(heroes, (d) => d.version), ([, [d]]) => vkey(d)).map(([v]) => v);
const versionIndex = new Map(heroes.map((d) => [d.version, vkey(d)]));
const games = d3.sort(d3.rollups(heroes, (v) => v.length, (d) => d.entry), ([, n]) => -n).map(([g]) => g);
const fmtInt = d3.format(",d");
const fmtPct = d3.format(".0%");
```

```js
// ---- Filters: one panel scopes every number, chart and table below it.
const fromInput = Inputs.select(versions, {label: "From version", value: versions[0]});
const toInput = Inputs.select(versions, {label: "To version", value: versions.at(-1)});
const typeInput = Inputs.select(["All", ...order.hero_type], {label: "Hero type"});
const sourceInput = Inputs.select(["All", ...order.sources], {label: "Source"});
const gameInput = Inputs.select(["All", ...games], {label: "Game"});
const searchInput = Inputs.text({label: "Search", placeholder: "Hero or character name"});
const colorInput = Inputs.checkbox(order.color, {label: "Color"});
const moveInput = Inputs.checkbox(order.move_type, {label: "Move"});
const genderInput = Inputs.checkbox(order.gender, {label: "Gender"});
const kindInput = Inputs.checkbox(order.kind, {label: "Solo / Duo"});
const rarityInput = Inputs.checkbox(order.rarity, {label: "Rarity"});
const weaponInput = Inputs.checkbox(order.weapon, {label: "Weapon"});
const unitInput = Inputs.radio(["Heroes", "Characters"], {label: "Count", value: "Heroes"});

// Clicking a bar toggles the matching filter input.
const INPUTS = {
  color: colorInput, move_type: moveInput, gender: genderInput, kind: kindInput, rarity: rarityInput,
  weapon: weaponInput, hero_type: typeInput, sources: sourceInput, entry: gameInput
};
function setInput(input, value) {
  input.value = value;
  input.dispatchEvent(new Event("input", {bubbles: true}));
}
function toggle(dim, value) {
  const input = INPUTS[dim];
  if (Array.isArray(input.value)) {
    setInput(input, input.value.includes(value) ? input.value.filter((v) => v !== value) : [...input.value, value]);
  } else {
    setInput(input, input.value === value ? "All" : value);
  }
}
function resetFilters() {
  for (const input of [colorInput, moveInput, genderInput, kindInput, rarityInput, weaponInput]) setInput(input, []);
  for (const input of [typeInput, sourceInput, gameInput]) setInput(input, "All");
  setInput(fromInput, versions[0]);
  setInput(toInput, versions.at(-1));
  setInput(searchInput, "");
}
const resetButton = Inputs.button("Reset filters", {reduce: resetFilters});
```

```js
const from = Generators.input(fromInput);
const to = Generators.input(toInput);
const heroType = Generators.input(typeInput);
const source = Generators.input(sourceInput);
const game = Generators.input(gameInput);
const search = Generators.input(searchInput);
const color = Generators.input(colorInput);
const move = Generators.input(moveInput);
const gender = Generators.input(genderInput);
const kind = Generators.input(kindInput);
const rarity = Generators.input(rarityInput);
const weapon = Generators.input(weaponInput);
const unit = Generators.input(unitInput);
```

```js
const fold = (s) => s.normalize("NFD").replace(/\p{Diacritic}/gu, "").toLowerCase();
const query = fold(search.trim());
const [lo, hi] = d3.extent([versionIndex.get(from), versionIndex.get(to)]);
const anyOf = (selected, value) => !selected.length || selected.includes(value);
const FILTERS = {
  version: (d) => vkey(d) >= lo && vkey(d) <= hi,
  color: (d) => anyOf(color, d.color),
  move_type: (d) => anyOf(move, d.move_type),
  gender: (d) => anyOf(gender, d.gender),
  kind: (d) => anyOf(kind, d.kind),
  rarity: (d) => anyOf(rarity, d.rarity),
  weapon: (d) => anyOf(weapon, d.weapon),
  hero_type: (d) => heroType === "All" || d.hero_type === heroType,
  sources: (d) => source === "All" || d.sources.includes(source),
  entry: (d) => game === "All" || d.entry === game,
  search: (d) => !query || [d.hero, ...d.characters].some((s) => fold(s).includes(query))
};
// All filters except one dimension's own, so its chart still shows every category.
const except = (dim) => heroes.filter((d) => Object.entries(FILTERS).every(([k, f]) => k === dim || f(d)));
const filtered = except(null);
const SELECTED = {
  color, move_type: move, gender, kind, rarity, weapon,
  hero_type: heroType === "All" ? [] : [heroType],
  sources: source === "All" ? [] : [source],
  entry: game === "All" ? [] : [game]
};
```

<div class="intro">
  <p class="crumb"><a href="../">← FEH Tools</a></p>
  <h1>FEH Heroes</h1>
  <p>All ${fmtInt(heroes.length)} heroes of <i>Fire Emblem Heroes</i> by version, color, weapon, movement, rarity, availability and gender.
  Data as of ${meta.scraped_at.slice(0, 10)} (up to Ver. ${meta.latest_version}).</p>
</div>

<div class="card filters">
  <div class="filter-row">${fromInput}${toInput}${typeInput}${sourceInput}${gameInput}${searchInput}</div>
  <div class="filter-row">${colorInput}${moveInput}${genderInput}${kindInput}</div>
  <div class="filter-row">${rarityInput}</div>
  <div class="filter-row">${weaponInput}</div>
  <div class="filter-row">${unitInput}${resetButton}<span class="hint">No box ticked = all. Click any bar below to filter by it. "Characters" counts each character of a Duo/Harmonized hero.</span></div>
</div>

```js
const nChars = d3.sum(filtered, (d) => d.n_characters);
const genderCount = (g) => d3.sum(filtered, (d) => d.genders.filter((x) => x === g).length);
const newest = d3.greatest(filtered, (d) => d.release_date + String(d.internal_id).padStart(5, "0"));
const span = filtered.length ? d3.extent(filtered, vkey) : null;
const vlabel = (k) => `${Math.floor(k / 100)}.${k % 100}`;
```

<div class="grid grid-cols-4">
  <div class="card kpi">
    <h2>Heroes</h2>
    <span class="big">${fmtInt(filtered.length)}</span>
    <div class="sub">${fmtPct(filtered.length / heroes.length)} of all ${fmtInt(heroes.length)}</div>
  </div>
  <div class="card kpi">
    <h2>Characters</h2>
    <span class="big">${fmtInt(nChars)}</span>
    <div class="sub">${fmtInt(nChars - filtered.length)} extra from Duo/Harmonized heroes</div>
  </div>
  <div class="card kpi">
    <h2>Female characters</h2>
    <span class="big">${nChars ? fmtPct(genderCount("Female") / nChars) : "–"}</span>
    <div class="sub">${fmtInt(genderCount("Female"))} female · ${fmtInt(genderCount("Male"))} male · ${fmtInt(genderCount("Other"))} other</div>
  </div>
  <div class="card kpi">
    <h2>Newest in selection</h2>
    <span class="big">${newest ? `Ver. ${newest.version}` : "–"}</span>
    <div class="sub">${newest ? `${newest.hero} · ${newest.release_date}` : "No heroes match"}</div>
  </div>
</div>

```js
const breakdownInput = Inputs.select(BREAKDOWNS, {label: "Split by", value: "color"});
const grainInput = Inputs.radio(["Major version", "Version"], {label: "Group by", value: "Major version"});
const shareInput = Inputs.radio(["Count", "Share"], {label: "Show", value: "Count"});
const breakdown = Generators.input(breakdownInput);
const grain = Generators.input(grainInput);
const share = Generators.input(shareInput);
```

```js
// Table twin of the release chart: one row per version, one column per category.
function releasesTable() {
  const items = units(filtered, breakdown, unit);
  const key = grain === "Major version" ? (d) => d.version_major : vkey;
  const label = grain === "Major version" ? (k) => `Ver. ${k}` : vlabel;
  const cats = order[breakdown];
  const rows = d3.sort(d3.rollups(items, (v) => v, key), ([k]) => k).map(([k, v]) => {
    const row = {Version: label(k)};
    for (const c of cats) row[c] = d3.sum(v.filter((d) => d.cat === c), (d) => d.w);
    row.Total = d3.sum(v, (d) => d.w);
    return row;
  });
  return Inputs.table(rows, {columns: ["Version", ...cats.filter((c) => rows.some((r) => r[c])), "Total"], rows: 12, select: false});
}
```

<div class="card">
  <h2>Releases per version</h2>
  <div class="chart-options">${breakdownInput}${grainInput}${shareInput}</div>
  ${filtered.length ? resize((width) => releasesChart(filtered, {dim: breakdown, unit, share: share === "Share", grain, dark, width})) : html`<div class="empty">No heroes match the filters.</div>`}
  <details><summary>Show as table</summary>${releasesTable()}</details>
</div>

```js
function countBy(dim, domain) {
  const counts = new Map(domain.map((c) => [c, 0]));
  const add = (c, n) => counts.has(c) && counts.set(c, counts.get(c) + n);
  for (const d of except(dim)) {
    const w = unit === "Characters" ? d.n_characters : 1;
    if (dim === "sources") d.sources.forEach((s) => add(s, w));
    else if (dim === "gender" && unit === "Characters") d.genders.forEach((g) => add(g, 1));
    else add(d[dim], w);
  }
  return domain.map((cat) => ({cat, count: counts.get(cat)}));
}
function breakdownCard(title, dim, domain = order[dim]) {
  return html`<div class="card">
    <h2>${title}</h2>
    ${resize((width) => breakdownChart(countBy(dim, domain), {
      dim, selected: SELECTED[dim], onToggle: (v) => toggle(dim, v), dark, width, unitLabel: unit
    }))}
  </div>`;
}
```

<div class="grid grid-cols-4">
  ${breakdownCard("Color", "color")}
  ${breakdownCard("Move type", "move_type")}
  ${breakdownCard("Gender", "gender")}
  ${breakdownCard("Solo / Duo / Harmonized", "kind")}
</div>

<div class="grid grid-cols-3">
  ${breakdownCard("Weapon", "weapon")}
  ${breakdownCard("Rarity", "rarity")}
  ${breakdownCard("Hero type", "hero_type")}
</div>

<div class="grid grid-cols-3">
  ${breakdownCard("Source", "sources")}
  ${breakdownCard("Game (entry)", "entry", games)}
  <div class="card">
    <h2>Weapon × move type</h2>
    ${resize((width) => heatmap(filtered, {dark, width, unit}))}
  </div>
</div>

<div class="grid grid-cols-1">
  <div class="card">
    <h2>Heroes <span class="muted" style="font-weight:400">· ${fmtInt(filtered.length)} matching, newest first</span></h2>
    ${Inputs.table(filtered, {
      columns: ["hero", "version", "release_date", "color", "weapon", "move_type", "rarity", "hero_type", "gender", "characters", "entry"],
      header: {
        hero: "Hero", version: "Ver.", release_date: "Released", color: "Color", weapon: "Weapon",
        move_type: "Move", rarity: "Rarity", hero_type: "Type", gender: "Gender", characters: "Characters", entry: "Game"
      },
      format: {
        hero: (h, i, data) => html`<a href=${data[i].url} target="_blank" rel="noopener">${h}</a>`,
        characters: (c) => c.join(" + ")
      },
      sort: "release_date",
      reverse: true,
      rows: 18,
      select: false,
      layout: "auto"
    })}
  </div>
</div>
