# FEH Stats

Statistics on the heroes of *Fire Emblem Heroes*: release versions, colors, weapons,
movement types, rarities, availability and gender, including Duo and Harmonized heroes.

## Data

Scraped from the [Fire Emblem Heroes Wiki](https://feheroes.fandom.com/) through the
MediaWiki API:

- [List of Heroes](https://feheroes.fandom.com/wiki/List_of_Heroes): one row per hero
- Cargo tables `Units`, `DuoHero`, `HarmonizedHero`, `VersionUpdates`: internal ID, gender,
  Duo/Harmonized characters, and game versions

A hero's **Version** is calculated the same way the wiki's hero infobox does it: the latest game
update released on or before the hero's release date.


## Setup

Requires [uv](https://docs.astral.sh/uv/).

```bash
uv run scrape.py             # download (cached per day) and rebuild feh.duckdb
uv run scrape.py --refresh   # force fresh downloads
uv run marimo edit notebooks/heroes.py   # exploratory notebook
```

## Dashboard

An interactive dashboard built with [Observable Framework](https://observablehq.com/framework/)
lives in [`dashboard/`](dashboard/) and is published to GitHub Pages on every push that changes it.

```bash
cd dashboard
npm install
npm run dev      # local preview at http://127.0.0.1:3000
```

### Updating the data

The [Update hero data](.github/workflows/update-data.yml) workflow scrapes the wiki daily. When the
hero list changed, it commits the new `dashboard/src/data/*.json` and redeploys the dashboard. To
run it now, start it from the Actions tab (*Run workflow*).

To update by hand:

```bash
uv run scrape.py --refresh   # scrape, validate, and export dashboard/src/data/*.json
git add dashboard/src/data && git commit -m "Update hero data" && git push
```

The push triggers the deploy workflow; the site updates a minute or two later.

## License

The code is licensed under the [MIT License](LICENSE).

The hero data (`dashboard/src/data/`) is derived from wiki content licensed under
[CC BY-SA](https://www.fandom.com/licensing) and is shared under the same license.
*Fire Emblem Heroes* and all hero names are trademarks of Nintendo / Intelligent Systems.
This is an unofficial fan project.
