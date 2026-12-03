"""Export the `heroes` table from feh.duckdb as compact JSON for the web dashboard.

Usage:
    uv run export.py

Writes dashboard/src/data/heroes.json (one object per hero) and
dashboard/src/data/meta.json (scrape time, counts). Commit both, then push to
redeploy the dashboard.
"""

import json
from pathlib import Path

import duckdb
import polars as pl

ROOT = Path(__file__).parent
DB_PATH = ROOT / "feh.duckdb"
OUT_DIR = ROOT / "dashboard" / "src" / "data"

HERO_TYPES = {
    "legendary": "Legendary",
    "mythic": "Mythic",
    "duo": "Duo",
    "harmonized": "Harmonized",
    "attuned": "Attuned",
    "rearmed": "Rearmed",
    "emblem": "Emblem",
    "aided": "Aided",
    "entwined": "Entwined",
    "chosen": "Chosen",
    "vista": "Vista",
}
# Summoning / reward sources, as the wiki's hero list tags them (see Module:HeroUtil).
SOURCES = {
    "regular_4_3_2_1": "General pool",
    "regular_5": "General pool (5★)",
    "specialRate": "4★ Special Rate",
    "special": "Special",
    "ghb": "Grand Hero Battle",
    "tempest": "Tempest Trials",
    "story": "Story",
}
# Extra tags only shown as links in the list's rarity cell.
TAG_HERO_TYPES = {"Ascended": "Ascended"}
TAG_SOURCES = {"CYL": "Choose Your Legends"}
ABILITIES = {"resplendent": "Resplendent", "refresher": "Refresher"}


def label_list(col: str, mapping: dict[str, str]) -> pl.Expr:
    return (
        pl.col(col)
        .list.eval(pl.element().replace_strict(mapping, default=None))
        .list.drop_nulls()
    )


def build(heroes: pl.DataFrame) -> pl.DataFrame:
    df = heroes.with_columns(
        hero_type=pl.concat_list(label_list("availability", HERO_TYPES), label_list("rarity_tags", TAG_HERO_TYPES))
        .list.first()
        .fill_null("Standard"),
        sources=pl.concat_list(label_list("availability", SOURCES), label_list("rarity_tags", TAG_SOURCES)),
        abilities=label_list("abilities", ABILITIES),
        kind=pl.when(pl.col("availability").list.contains("duo"))
        .then(pl.lit("Duo"))
        .when(pl.col("availability").list.contains("harmonized"))
        .then(pl.lit("Harmonized"))
        .otherwise(pl.lit("Solo")),
        rarity=pl.when(pl.col("special_rate"))
        .then(pl.lit("4★ SR"))
        .when(pl.col("rarity_min") == pl.col("rarity_max"))
        .then(pl.format("{}★", "rarity_min"))
        .otherwise(pl.format("{}–{}★", "rarity_min", "rarity_max")),
        range=pl.when(pl.col("range") == 1).then(pl.lit("Melee")).otherwise(pl.lit("Ranged")),
        # Use the infobox date when known: that's the date the Version is derived from.
        release_date=pl.coalesce("wiki_release_date", "release_date").dt.to_string("%Y-%m-%d"),
    )
    return df.select(
        "hero", "name", "title", "url", "internal_id",
        "version", "version_major", "version_minor", "release_date",
        "color", "weapon", "move_type", "range", "damage_type",
        "rarity", "rarity_min", "rarity_max", "special_rate",
        "hero_type", "kind", "sources", "abilities",
        "gender", "genders", "characters", "n_characters",
        "entry", "appears_in",
    ).sort("internal_id")


def main() -> None:
    with duckdb.connect(DB_PATH, read_only=True) as con:
        heroes = con.sql("SELECT * FROM heroes").pl()
    df = build(heroes)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    rows = df.to_dicts()
    (OUT_DIR / "heroes.json").write_text(json.dumps(rows, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    meta = {
        "scraped_at": heroes["scraped_at"].max().isoformat(timespec="minutes"),
        "heroes": df.height,
        "latest_version": df.sort(["version_major", "version_minor"])["version"][-1],
        "source": "https://feheroes.fandom.com/wiki/List_of_Heroes",
    }
    (OUT_DIR / "meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    size = (OUT_DIR / "heroes.json").stat().st_size
    print(f"Exported {df.height} heroes to {(OUT_DIR / 'heroes.json').relative_to(ROOT)} ({size / 1024:.0f} KB)")


if __name__ == "__main__":
    main()
