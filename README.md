# FEH Stats

Statistics on the heroes of *Fire Emblem Heroes*: release versions, colors, weapons,
movement types, rarities, availability and gender, including Duo and Harmonized heroes.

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

## Dashboard

An interactive dashboard built with [Observable Framework](https://observablehq.com/framework/)
lives in [`dashboard/`](dashboard/) and is published to GitHub Pages.

```bash
cd dashboard
npm install
npm run dev      # local preview at http://127.0.0.1:3000
```

### Updating the data

The [Update hero data](.github/workflows/update-data.yml) workflow scrapes the wiki daily.

To update by hand:

```bash
uv run scrape.py --refresh   # scrape, validate, and export dashboard/src/data/*.json
git add dashboard/src/data && git commit -m "Update hero data" && git push
```

## License

The code is licensed under the [MIT License](LICENSE).

The hero data (`dashboard/src/data/`) is derived from wiki content licensed under
[CC BY-SA](https://www.fandom.com/licensing) and is shared under the same license.
*Fire Emblem Heroes* and all hero names are trademarks of Nintendo / Intelligent Systems.
This is an unofficial fan project.
