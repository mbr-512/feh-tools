"""Export the `heroes` table from feh.duckdb as compact JSON for the website.

Usage:
    uv run export.py

Writes site/src/data/heroes.json (one object per hero) and
site/src/data/meta.json (scrape time, counts). Commit both, then push to
redeploy the site.

New wiki classes are not dropped: an availability class or ability that is not in the
mappings below is labeled from its class name (as a hero type / ability) and reported
as a warning. Category values not seen in the previous export are reported as notices.
In GitHub Actions both show up as annotations on the workflow run.
"""

import json
import os
import re
from pathlib import Path

import duckdb
import polars as pl

ROOT = Path(__file__).parent
DB_PATH = ROOT / "feh.duckdb"
OUT_DIR = ROOT / "site" / "src" / "data"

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


# Dashboard categories, compared with the previous export to report new values.
SCALAR_DIMS = ["color", "weapon", "move_type", "range", "damage_type", "rarity",
               "hero_type", "kind", "gender", "entry"]
LIST_DIMS = ["sources", "abilities"]


def annotate(level: str, title: str, message: str) -> None:
    """Print a GitHub Actions annotation (warning/notice), or a plain line locally."""
    if os.environ.get("GITHUB_ACTIONS") == "true":
        print(f"::{level} title={title}::{message}")
    else:
        print(f"{level.capitalize()}: {title}: {message}")


def humanize(cls: str) -> str:
    """Wiki class name -> label, e.g. "newType" / "new_type" -> "New Type"."""
    words = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", cls).replace("_", " ").split()
    return " ".join(w[:1].upper() + w[1:] for w in words)


def unmapped(heroes: pl.DataFrame, col: str, *known: dict[str, str]) -> dict[str, str]:
    """Classes in a list column that no mapping knows -> fallback labels."""
    seen = set(heroes[col].explode().drop_nulls().unique().to_list())
    return {c: humanize(c) for c in sorted(seen - set().union(*known))}


def label_list(col: str, mapping: dict[str, str]) -> pl.Expr:
    return (
        pl.col(col)
        .list.eval(pl.element().replace_strict(mapping, default=None))
        .list.drop_nulls()
    )


def build(heroes: pl.DataFrame) -> pl.DataFrame:
    # An unknown availability class is most likely a new hero type (new sources are rarer);
    # it only applies when the hero has no known type.
    new_classes = unmapped(heroes, "availability", HERO_TYPES, SOURCES)
    new_abilities = unmapped(heroes, "abilities", ABILITIES)
    for col, new in [("availability", new_classes), ("abilities", new_abilities)]:
        if new:
            labels = ", ".join(f"{c} -> {label}" for c, label in new.items())
            annotate("warning", f"Unmapped wiki {col} class",
                     f"{labels}. Labeled from the class name; add them to export.py to name them properly.")
    abilities = {**ABILITIES, **new_abilities}

    df = heroes.with_columns(
        hero_type=pl.concat_list(
            label_list("availability", HERO_TYPES),
            label_list("rarity_tags", TAG_HERO_TYPES),
            label_list("availability", new_classes),
        )
        .list.first()
        .fill_null("Standard"),
        sources=pl.concat_list(label_list("availability", SOURCES), label_list("rarity_tags", TAG_SOURCES)),
        abilities=label_list("abilities", abilities),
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


def categories(rows: list[dict]) -> dict[str, set]:
    cats = {dim: {r.get(dim) for r in rows} - {None} for dim in SCALAR_DIMS}
    cats |= {dim: {v for r in rows for v in r.get(dim) or []} for dim in LIST_DIMS}
    return cats


def report_new_values(rows: list[dict]) -> None:
    """Notice for category values that the previous export did not have."""
    path = OUT_DIR / "heroes.json"
    if not path.exists():
        return
    old = categories(json.loads(path.read_text(encoding="utf-8")))
    for dim, values in categories(rows).items():
        if new := sorted(map(str, values - old[dim])):
            annotate("notice", f"New {dim} value", f"{', '.join(new)} (first seen in this export)")


def main() -> None:
    with duckdb.connect(DB_PATH, read_only=True) as con:
        heroes = con.sql("SELECT * FROM heroes").pl()
    df = build(heroes)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    rows = df.to_dicts()
    report_new_values(rows)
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
