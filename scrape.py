"""Scrape the FEH wiki hero list into DuckDB.

Usage:
    uv run scrape.py            # reuse today's cached downloads if present
    uv run scrape.py --refresh  # force fresh downloads

Sources (all via the MediaWiki API, throttled):
  * "List of Heroes" page   -> one row per hero (color, weapon, move, rarities, ...)
  * Cargo table `Units`     -> Internal ID, Tag ID, release/addition dates
  * Cargo table `VersionUpdates` -> game versions, used to derive each hero's Version
    exactly like the wiki's Hero Infobox does: the latest update (Major.Minor)
    released on or before the hero's release date.

Raw downloads are kept in data/raw/ so parsing can be re-run (or changed)
without re-downloading. The result replaces the `heroes` table in feh.duckdb and,
if validation passes, is exported for the website (see export.py).
"""

import argparse
import html
import json
import re
import time
from datetime import date, datetime
from pathlib import Path

import duckdb
import httpx
import polars as pl
from bs4 import BeautifulSoup

ROOT = Path(__file__).parent
RAW_DIR = ROOT / "data" / "raw"
DB_PATH = ROOT / "feh.duckdb"
WIKI = "https://feheroes.fandom.com"
API_URL = f"{WIKI}/api.php"
PAGE = "List_of_Heroes"

REQUEST_DELAY = 5.0  # seconds between API calls; the wiki rate-limits bursts
RETRY_WAITS = [30, 60, 120, 240]
MAX_RETRY_AFTER = 300  # cap for a server-sent Retry-After, in seconds
EXIT_RATE_LIMITED = 75  # EX_TEMPFAIL: try again later; the update workflow skips the day


class RateLimited(RuntimeError):
    pass

_client = httpx.Client(headers={"User-Agent": "feh-tools/0.1 (+https://github.com/mbr-512/feh-tools)"}, timeout=60)
_last_request = 0.0


# --------------------------------------------------------------------------- API


def retry_after(resp: httpx.Response) -> int:
    """Server-requested wait in seconds (Retry-After), 0 if absent or not a number."""
    value = resp.headers.get("Retry-After", "")
    return min(int(value), MAX_RETRY_AFTER) if value.isdigit() else 0


def api_get(params: dict) -> dict:
    """GET the MediaWiki API with throttling and retry on rate limits."""
    global _last_request
    hint = 0
    for attempt, wait in enumerate([0, *RETRY_WAITS]):
        if attempt:
            wait = max(wait, hint)
            print(f"  rate-limited ({reason}), waiting {wait}s (retry {attempt}/{len(RETRY_WAITS)}) ...")
            time.sleep(wait)
        time.sleep(max(0.0, REQUEST_DELAY - (time.monotonic() - _last_request)))
        _last_request = time.monotonic()
        resp = _client.get(API_URL, params={"format": "json", **params})
        hint = retry_after(resp)
        if resp.status_code == 429:
            reason = "HTTP 429" + (f", Retry-After {hint}s" if hint else "")
            continue
        resp.raise_for_status()
        data = resp.json()
        if data.get("error", {}).get("code") == "ratelimited":
            reason = "API error ratelimited"
            continue
        if "error" in data:
            raise RuntimeError(f"API error: {data['error']}")
        return data
    raise RateLimited(f"Still rate-limited after all retries ({reason}) - try again later.")


def cargo_query(table: str, fields: list[str], order_by: str) -> list[dict]:
    """Fetch a whole Cargo table, 500 rows per request."""
    rows, offset = [], 0
    while True:
        data = api_get(
            {
                "action": "cargoquery",
                "tables": table,
                "fields": ",".join(fields),
                "order_by": order_by,
                "limit": 500,
                "offset": offset,
            }
        )
        batch = [r["title"] for r in data.get("cargoquery", [])]
        rows += batch
        print(f"  {table}: {len(rows)} rows")
        if len(batch) < 500:
            return rows
        offset += 500


def cached(name: str, suffix: str, refresh: bool, download) -> tuple[str, Path]:
    """Return today's cached download, or download and cache it."""
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    path = RAW_DIR / f"{name}_{date.today().isoformat()}.{suffix}"
    if path.exists() and not refresh:
        print(f"Using cached {path.relative_to(ROOT)}")
        return path.read_text(encoding="utf-8"), path
    print(f"Downloading {name} ...")
    text = download()
    path.write_text(text, encoding="utf-8")
    print(f"Saved {path.relative_to(ROOT)} ({len(text) / 1e6:.2f} MB)")
    return text, path


def fetch_list_html(refresh: bool) -> tuple[str, Path]:
    return cached(
        "list_of_heroes", "html", refresh,
        lambda: api_get({"action": "parse", "page": PAGE, "prop": "text", "formatversion": 2})["parse"]["text"],
    )


def fetch_units(refresh: bool) -> pl.DataFrame:
    fields = ["_pageName=page", "WikiName", "Person", "Gender", "IntID", "TagID", "ReleaseDate", "AdditionDate"]
    keys = [f.split("=")[-1] for f in fields]
    download = lambda: json.dumps(cargo_query("Units", fields, "IntID"))  # noqa: E731
    text, _ = cached("cargo_units", "json", refresh, download)
    if not set(keys) <= set(json.loads(text)[0]):  # cache predates a newly added field
        text, _ = cached("cargo_units", "json", True, download)
    # Units also holds enemy-only variants (TagID "EID_...", separate ID range); playable heroes are "PID_...".
    return pl.DataFrame(json.loads(text)).filter(pl.col("TagID").str.starts_with("PID_")).select(
        pl.col("page"),
        pl.col("IntID").cast(pl.Int64).alias("internal_id"),
        pl.col("TagID").alias("tag_id"),
        pl.col("Person").alias("person"),
        pl.col("Gender").alias("gender_raw"),
        pl.col("ReleaseDate").str.to_date(strict=False).alias("wiki_release_date"),
        pl.col("AdditionDate").str.to_date(strict=False).alias("addition_date"),
    )


def fetch_companions(refresh: bool) -> pl.DataFrame:
    """Second (and rare third) character of Duo and Harmonized heroes."""
    fields = ["_pageName=page", "WikiSecondPerson", "WikiThirdPerson"]

    def download() -> str:
        rows = []
        for table in ["DuoHero", "HarmonizedHero"]:
            rows += cargo_query(table, fields, "_pageName")
        return json.dumps(rows)

    text, _ = cached("cargo_duo_harmonized", "json", refresh, download)
    empty_to_null = lambda c: pl.when(pl.col(c).str.strip_chars() != "").then(pl.col(c).str.strip_chars())  # noqa: E731
    return pl.DataFrame(json.loads(text)).select(
        "page",
        empty_to_null("WikiSecondPerson").alias("second_person"),
        empty_to_null("WikiThirdPerson").alias("third_person"),
    )


def fetch_versions(refresh: bool) -> pl.DataFrame:
    fields = ["Version", "Major", "Minor", "Patch", "ReleaseTime"]
    text, _ = cached(
        "cargo_versions", "json", refresh, lambda: json.dumps(cargo_query("VersionUpdates", fields, "ReleaseTime"))
    )
    return (
        pl.DataFrame(json.loads(text))
        .select(
            pl.col("Major").cast(pl.Int64).alias("version_major"),
            pl.col("Minor").cast(pl.Int64).alias("version_minor"),
            pl.col("ReleaseTime").str.to_datetime("%Y-%m-%d %H:%M:%S").alias("version_time"),
        )
        .with_columns(version_date=pl.col("version_time").dt.date())
        .sort("version_time")
    )


# ------------------------------------------------------------------ list parsing


def split_attr(value: str | None) -> list[str]:
    if not value:
        return []
    return [v for v in html.unescape(value).split(";") if v]


def icon_alt(cell) -> str | None:
    img = cell.find("img")
    return img.get("alt") if img else None


def sort_int(cell) -> int | None:
    v = cell.get("data-sort-value")
    return int(v) if v and v.lstrip("-").isdigit() else None


def parse_rarities(cell) -> tuple[int | None, int | None, bool, list[str]]:
    """Rarity cell -> (min, max, special_rate, tags).

    Rarities come from the star icons ("Icon_Rarity_4.5.png" = 4★ Special Rate, shown as
    "4 SR"); tags are the links below them (Grand Hero Battle, CYL, Ascended, ...).
    """
    keys = [img.get("data-image-key", "") for img in cell.find_all("img")]
    values = [float(m.group(1)) for k in keys if (m := re.search(r"Icon_Rarity_([\d.]+)\.", k))]
    special_rate = 4.5 in values
    nums = [int(v) for v in values]  # 4.5 -> 4: summoned at 4★ (special rate)
    tags = [a.get_text(strip=True) for a in cell.find_all("a")]
    return (min(nums), max(nums), special_rate, tags) if nums else (None, None, special_rate, tags)


def parse(text: str) -> pl.DataFrame:
    soup = BeautifulSoup(text, "lxml")
    rows = soup.select("table.wikitable tr.hero-filter-element")
    records = []
    for tr in rows:
        tds = tr.find_all("td", recursive=False)
        if len(tds) < 8:
            continue
        _, hero, appears, entry, move, weapon, rarities, release = tds[:8]

        link = hero.find("a")
        full_name = hero.get_text(strip=True)
        name, _, title = full_name.partition(": ")
        # e.g. "Lance;Blue;Close;Melee;Physical" or "Staff;Colorless;Magical;Ranged":
        # weapon and color come first, the rest is an unordered set of tags.
        props = split_attr(tr.get("data-weapon-props"))
        tags = props[2:]
        rmin, rmax, special_rate, rarity_tags = parse_rarities(rarities)
        rel = release.get_text(strip=True)

        records.append(
            {
                "hero": full_name,
                "name": name,
                "title": title or None,
                "page": link.get("title") if link else full_name,
                "url": WIKI + link["href"] if link else None,
                # Duo/Harmonized heroes link several games in one cell.
                "appears_in": [a.get_text(strip=True) for a in appears.find_all("a")]
                or [appears.get_text(strip=True)],
                "entry": icon_alt(entry),
                "entry_id": sort_int(entry),
                "move_type": tr.get("data-move-type") or icon_alt(move),
                "weapon_type": tr.get("data-weapon-type") or icon_alt(weapon),
                "weapon": props[0] if len(props) > 0 else None,
                "color": props[1] if len(props) > 1 else None,
                "range": 2 if "Ranged" in tags else 1,
                "damage_type": "Magical" if "Magical" in tags else "Physical",
                "weapon_tags": tags,
                "rarity_min": rmin,
                "rarity_max": rmax,
                "special_rate": special_rate,
                "rarity_tags": rarity_tags,
                "release_date": datetime.strptime(rel, "%Y-%m-%d").date() if rel else None,
                "availability": split_attr(tr.get("data-availability-classes")),
                "abilities": split_attr(tr.get("data-abilities")),
            }
        )
    return pl.DataFrame(records)


# -------------------------------------------------------------------- enrichment


GENDER_CODES = {"M": "Male", "F": "Female", "N": "Other"}


def parse_gender(raw: str | None) -> list[str] | None:
    """Wiki Gender field -> one entry per character.

    Solo heroes use "Male"/"Female" or a single code; Duo/Harmonized heroes use one
    letter per character ("MF" = male + female). "N" = no/unspecified gender.
    """
    if not raw:
        return None
    if raw in ("Male", "Female"):
        return [raw]
    if not set(raw) <= GENDER_CODES.keys():
        return None  # unknown code -> flagged by validate()
    return [GENDER_CODES[c] for c in raw]


def add_characters(df: pl.DataFrame) -> pl.DataFrame:
    """Add `characters` and per-character `genders`.

    The wiki's gender code can be shorter than the cast (Palla: Sisterly Trio has 3
    characters but a 2-letter code); missing entries are filled from the gender of
    that character's own solo heroes.
    """
    df = df.with_columns(
        # A third person that repeats an earlier one is a wiki data slip (e.g. Dimitri: Dual Idealists).
        third_person=pl.when(
            (pl.col("third_person") != pl.col("person")) & (pl.col("third_person") != pl.col("second_person"))
        ).then(pl.col("third_person")),
    ).with_columns(
        characters=pl.concat_list("person", "second_person", "third_person").list.drop_nulls(),
        _codes=pl.col("gender_raw").map_elements(parse_gender, return_dtype=pl.List(pl.String)),
    )

    # Gender of each character according to their solo heroes (only where unambiguous).
    solo = (
        df.filter(pl.col("second_person").is_null() & (pl.col("_codes").list.len() == 1))
        .group_by("person")
        .agg(pl.col("_codes").list.first().unique())
        .filter(pl.col("_codes").list.len() == 1)
    )
    solo_gender = dict(zip(solo["person"], solo["_codes"].list.first()))

    genders, filled, disagree = [], [], []
    for hero, chars, codes in df.select("hero", "characters", "_codes").iter_rows():
        g = list(codes or [])
        for i, char in enumerate(chars):
            known = solo_gender.get(char)
            if i >= len(g):
                g.append(known)
                filled.append(f"{hero}: {char} -> {known}")
            elif len(chars) > 1 and known and known != g[i]:
                disagree.append(f"{hero}: {char} is {g[i]} here, {known} in solo heroes")
        genders.append(g or None)

    for label, items in [("filled from solo heroes", filled), ("differs from solo heroes", disagree)]:
        if items:
            print(f"Note: gender {label}: " + "; ".join(items))
    return df.with_columns(genders=pl.Series(genders, dtype=pl.List(pl.String))).drop("_codes")


def enrich(
    heroes: pl.DataFrame, units: pl.DataFrame, companions: pl.DataFrame, versions: pl.DataFrame
) -> pl.DataFrame:
    df = heroes.join(units, on="page", how="left").join(companions, on="page", how="left")
    df = add_characters(df).with_columns(
        n_characters=pl.col("characters").list.len(),
        # One label per hero: the shared gender, or "Mixed" for e.g. a male + female Duo.
        gender=pl.when(pl.col("genders").list.n_unique() == 1)
        .then(pl.col("genders").list.first())
        .when(pl.col("genders").is_not_null())
        .then(pl.lit("Mixed")),
    )
    # Same rule as the wiki's Hero Infobox: latest VersionUpdate with DATE(ReleaseTime) <= hero release date.
    df = (
        df.with_columns(_ver_key=pl.coalesce("wiki_release_date", "release_date"))
        .sort("_ver_key")
        .join_asof(versions.drop("version_time"), left_on="_ver_key", right_on="version_date", strategy="backward")
        .with_columns(
            version=pl.when(pl.col("version_major").is_not_null()).then(
                pl.format("{}.{}", "version_major", "version_minor")
            )
        )
        .drop("_ver_key", "version_date")
        .sort("hero")
    )
    # Put the new IDs next to the hero name.
    first = ["hero", "name", "title", "internal_id", "version", "version_major", "version_minor",
             "gender", "genders", "n_characters", "characters", "person", "second_person", "third_person"]
    return df.select(first + [c for c in df.columns if c not in first])


def validate(df: pl.DataFrame) -> list[str]:
    problems = []
    for col in ["internal_id", "version", "gender"]:
        missing = df.filter(pl.col(col).is_null())
        if missing.height:
            problems.append(f"{missing.height} heroes without {col}: {missing['hero'].head(10).to_list()}")
    multi = pl.col("availability").list.contains("duo") | pl.col("availability").list.contains("harmonized")
    wrong_cast = df.filter(multi != pl.col("second_person").is_not_null())
    if wrong_cast.height:
        problems.append(f"Duo/Harmonized status vs. second character mismatch: {wrong_cast['hero'].head(10).to_list()}")
    wrong_count = df.filter(
        (pl.col("genders").list.len() != pl.col("n_characters")) | pl.col("genders").list.contains(None)
    )
    if wrong_count.height:
        problems.append(f"genders don't cover all characters: {wrong_count.select('hero', 'gender_raw').rows()[:10]}")
    dupes = df.filter(pl.col("internal_id").is_not_null() & pl.col("internal_id").is_duplicated())
    if dupes.height:
        problems.append(f"duplicate internal_id: {dupes.select('hero', 'internal_id').rows()[:10]}")
    mismatch = df.filter(pl.col("wiki_release_date") != pl.col("release_date"))
    if mismatch.height:
        # Informational only: Version is derived from the infobox date, like on the wiki.
        print(f"Note: {mismatch.height} heroes have a different release date in the list vs. their infobox.")
    return problems


def save(df: pl.DataFrame, source: Path) -> None:
    df = df.with_columns(
        scraped_from=pl.lit(source.name),
        scraped_at=pl.lit(datetime.now()),
    )
    with duckdb.connect(DB_PATH) as con:
        con.execute("CREATE OR REPLACE TABLE heroes AS SELECT * FROM df")
        n = con.execute("SELECT count(*) FROM heroes").fetchone()[0]
    print(f"Wrote {n} heroes to {DB_PATH.name} (table: heroes)")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--refresh", action="store_true", help="force re-download")
    args = ap.parse_args()

    try:
        text, path = fetch_list_html(args.refresh)
        units, companions, versions = fetch_units(args.refresh), fetch_companions(args.refresh), fetch_versions(args.refresh)
    except RateLimited as e:
        print(f"\n{e}\nNothing was changed.")
        raise SystemExit(EXIT_RATE_LIMITED)
    heroes = parse(text)
    if heroes.is_empty():
        raise SystemExit("No hero rows parsed - did the wiki page layout change?")
    df = enrich(heroes, units, companions, versions)

    problems = validate(df)
    print(df.select("hero", "internal_id", "version", "release_date").head(5))
    save(df, path)
    if problems:
        print("\nVALIDATION FAILED:")
        for p in problems:
            print(f"  - {p}")
        raise SystemExit(1)
    print(f"Validation OK: all {df.height} heroes have an internal_id, a version, a gender per character.")

    import export  # refresh the site data only from validated data

    export.main()


if __name__ == "__main__":
    main()
