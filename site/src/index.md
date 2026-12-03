---
title: FEH Tools
---

<style>
:root { --serif: var(--sans-serif); }
.intro h1 { margin-bottom: 0.25rem; }
.intro p { margin-top: 0; color: var(--theme-foreground-muted); max-width: none; }
.tools { display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); gap: 1rem; }
.tools a.card { display: block; margin: 0; text-decoration: none; color: inherit; }
.tools a.card:hover { border-color: var(--theme-foreground-focus); }
.tools h2 { margin: 0 0 0.35rem; color: var(--theme-foreground-focus); }
.tools p { margin: 0; color: var(--theme-foreground-muted); }
</style>

```js
const meta = FileAttachment("data/meta.json").json();
```

<div class="intro">
  <h1>FEH Tools</h1>
  <p>Tools for <i>Fire Emblem Heroes</i>, built from <a href="https://feheroes.fandom.com/">Fire Emblem Heroes Wiki</a> data
  (updated ${meta.scraped_at.slice(0, 10)}, up to Ver. ${meta.latest_version}).</p>
</div>

<div class="tools">
  <a class="card" href="./heroes/">
    <h2>FEH Heroes</h2>
    <p>Filter all ${meta.heroes.toLocaleString("en-US")} heroes by version, color, weapon, movement, rarity, availability, game and gender, with charts for every breakdown.</p>
  </a>
</div>
