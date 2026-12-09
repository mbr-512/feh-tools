# FEH Tools

Tools for *Fire Emblem Heroes*, built from wiki data and published at
<https://mbr-512.github.io/feh-tools/>.

| Tool | Path | What it does |
|---|---|---|
| FEH Heroes | [`/heroes/`](https://mbr-512.github.io/feh-tools/heroes/) | Filter all heroes by version, color, weapon, movement, rarity, availability, game and gender, including Duo and Harmonized heroes |

## Data

Scraped from the [Fire Emblem Heroes Wiki](https://feheroes.fandom.com/):

- [List of Heroes](https://feheroes.fandom.com/wiki/List_of_Heroes): one row per hero
- Cargo tables `Units`, `DuoHero`, `HarmonizedHero`, `VersionUpdates`: internal ID, gender,
  Duo/Harmonized characters, and game versions

## Setup

Requires [uv](https://docs.astral.sh/uv/).

```bash
uv run scrape.py             # download (cached per day) and rebuild feh.duckdb
uv run scrape.py --refresh   # force fresh downloads
uv run marimo edit notebooks/heroes.py   # exploratory notebook
```

## Website

The site is built with [Observable Framework](https://observablehq.com/framework/) from
[`site/`](site/) and published to GitHub Pages on every push that changes it.

```
site/src/
  index.md          landing page            -> /feh-tools/
  heroes/index.md   FEH Heroes              -> /feh-tools/heroes/
  components/       shared JS (charts)
  data/             shared data, written by export.py
```

A new tool is a new folder `site/src/<tool>/index.md`, plus a card on the landing page.

```bash
cd site
npm install
npm run dev      # local preview at http://127.0.0.1:3000
```

### Updating the data

The [Update hero data](.github/workflows/update-data.yml) workflow scrapes the wiki daily.

New categories need no code change: new weapons, move types, rarities and the like appear in
the dashboard filters and charts automatically, after the known ones
([`order.js`](site/src/components/order.js)). An availability class or ability the export doesn't
know yet is labeled from its wiki class name (`newType` → "New Type"). The workflow run shows a
**warning** for such unmapped classes and a **notice** for every value seen for the first time;
add a proper label in [`export.py`](export.py) or a position in `order.js` if you like.

The wiki sometimes rate-limits GitHub's shared runners. The scraper then waits and retries; if it
is still refused, the run skips that day with a **warning** and leaves the data unchanged. The run
only fails (and GitHub emails you) when no scrape has succeeded for 3 days.

To update by hand:

```bash
uv run scrape.py --refresh   # scrape, validate, and export site/src/data/*.json
git add site/src/data && git commit -m "Update hero data" && git push
```

## License

The code is licensed under the [MIT License](LICENSE).

The hero data (`site/src/data/`) is derived from wiki content licensed under
[CC BY-SA](https://www.fandom.com/licensing) and is shared under the same license.
*Fire Emblem Heroes* and all hero names are trademarks of Nintendo / Intelligent Systems.
This is an unofficial fan project.
