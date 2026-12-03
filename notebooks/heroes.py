import marimo

__generated_with = "0.26.0"
app = marimo.App(width="medium")


@app.cell
def _():
    from pathlib import Path

    import altair as alt
    import duckdb
    import marimo as mo
    import polars as pl

    DB_PATH = Path(__file__).parent.parent / "feh.duckdb"

    # Game weapon colors -> chart colors (Colorless is deliberately neutral gray).
    COLOR_ORDER = ["Red", "Blue", "Green", "Colorless"]
    COLOR_SCALE = alt.Scale(domain=COLOR_ORDER, range=["#e34948", "#2a78d6", "#008300", "#8a8984"])

    # Fixed categorical slots, so a gender keeps its color whatever is filtered.
    GENDER_ORDER = ["Female", "Male", "Mixed", "Other"]
    GENDER_SCALE = alt.Scale(domain=GENDER_ORDER, range=["#2a78d6", "#eb6834", "#1baf7a", "#eda100"])
    return COLOR_ORDER, COLOR_SCALE, DB_PATH, GENDER_ORDER, GENDER_SCALE, alt, duckdb, mo, pl


@app.cell
def _(DB_PATH, duckdb):
    # Load into memory and close the connection right away, so `uv run scrape.py`
    # can still write to the DB while this notebook is open.
    with duckdb.connect(DB_PATH, read_only=True) as _con:
        heroes = _con.sql("SELECT * FROM heroes").pl()
    return (heroes,)


@app.cell
def _(heroes, mo, pl):
    _latest = heroes.sort("release_date").tail(1).row(0, named=True)
    mo.hstack(
        [
            mo.stat(label="Heroes", value=f"{heroes.height:,}"),
            mo.stat(label="Source games", value=str(heroes["appears_in"].explode().n_unique())),
            mo.stat(
                label="5★-only heroes",
                value=f"{heroes.filter(pl.col('rarity_min') == 5).height:,}",
            ),
            mo.stat(label="Latest release", value=str(_latest["release_date"]), caption=_latest["hero"]),
        ],
        justify="start",
        gap=2,
    )


@app.cell
def _(mo):
    mo.md("""
    ## Explore
    Filter the table below; it's sortable and searchable too.
    """)


@app.cell
def _(COLOR_ORDER, GENDER_ORDER, heroes, mo):
    color_filter = mo.ui.multiselect(options=COLOR_ORDER, label="Color")
    move_filter = mo.ui.multiselect(options=sorted(heroes["move_type"].unique().to_list()), label="Move")
    weapon_filter = mo.ui.multiselect(options=sorted(heroes["weapon"].unique().to_list()), label="Weapon")
    gender_filter = mo.ui.multiselect(options=GENDER_ORDER, label="Gender")
    mo.hstack([color_filter, move_filter, weapon_filter, gender_filter], justify="start")
    return color_filter, gender_filter, move_filter, weapon_filter


@app.cell
def _(color_filter, gender_filter, heroes, mo, move_filter, pl, weapon_filter):
    filtered = heroes
    for _col, _ui in [
        ("color", color_filter),
        ("move_type", move_filter),
        ("weapon", weapon_filter),
        ("gender", gender_filter),
    ]:
        if _ui.value:
            filtered = filtered.filter(pl.col(_col).is_in(_ui.value))

    mo.ui.table(
        filtered.select(
            "hero", "internal_id", "version", "characters", "gender", "genders", "color", "weapon", "move_type",
            "rarity_min", "rarity_max",
            "release_date", "appears_in", "availability",
        ),
        page_size=15,
        label=f"{filtered.height:,} heroes",
    )
    return (filtered,)


@app.cell
def _(mo):
    mo.md("""
    ## Releases per major version by color
    A hero's Version is the game update that was live on its release date, as shown on the wiki.
    """)


@app.cell
def _(COLOR_ORDER, COLOR_SCALE, alt, filtered, pl):
    _per_version = (
        filtered.group_by("version_major", "color")
        .agg(
            pl.len().alias("heroes"),
            pl.col("version").sort_by(["version_minor"]).first().alias("from"),
            pl.col("version").sort_by(["version_minor"]).last().alias("to"),
        )
        .with_columns(major=pl.format("Ver. {}", "version_major"))
    )
    alt.Chart(_per_version).mark_bar(stroke="#fcfcfb", strokeWidth=2).encode(
        x=alt.X(
            "major:O",
            title=None,
            sort=alt.EncodingSortField("version_major", op="min", order="ascending"),
            axis=alt.Axis(labelAngle=0),
        ),
        y=alt.Y("heroes:Q", title="Heroes released", axis=alt.Axis(grid=True, gridOpacity=0.3)),
        color=alt.Color("color:N", scale=COLOR_SCALE, sort=COLOR_ORDER, title="Color"),
        order=alt.Order("color_rank:Q"),
        tooltip=[
            alt.Tooltip("major:O", title="Major version"),
            "color:N",
            "heroes:Q",
            alt.Tooltip("from:N", title="First version"),
            alt.Tooltip("to:N", title="Last version"),
        ],
    ).transform_calculate(
        color_rank=f"indexof({COLOR_ORDER}, datum.color)"
    ).properties(width="container", height=280)


@app.cell
def _(mo):
    mo.md("""
    ## Gender per major version
    From the wiki's Gender field. *By hero*: Duo/Harmonized heroes count once, as "Mixed" if their
    characters differ. *By character*: each Duo/Harmonized hero counts once per character
    (two, or three for Palla: Sisterly Trio).
    "Other" = no or unspecified gender (e.g. Bramimond, Limstella, the Flame Emperor).
    """)


@app.cell
def _(mo):
    gender_unit = mo.ui.radio(options=["By hero", "By character"], value="By hero", inline=True)
    gender_scale = mo.ui.radio(options=["Count", "Share"], value="Count", inline=True)
    mo.hstack([gender_unit, gender_scale], justify="start", gap=2)
    return gender_scale, gender_unit


@app.cell
def _(GENDER_ORDER, GENDER_SCALE, alt, filtered, gender_scale, gender_unit, pl):
    _by_char = gender_unit.value == "By character"
    _unit = "characters" if _by_char else "heroes"
    _src = filtered.explode("genders").with_columns(gender=pl.col("genders")) if _by_char else filtered
    _per_version = (
        _src.group_by("version_major", "gender")
        .len(_unit)
        .with_columns(
            major=pl.format("Ver. {}", "version_major"),
            share=pl.col(_unit) / pl.col(_unit).sum().over("version_major"),
            gender_rank=pl.col("gender").replace_strict(GENDER_ORDER, list(range(len(GENDER_ORDER)))),
        )
    )
    _share = gender_scale.value == "Share"
    alt.Chart(_per_version).mark_bar(stroke="#fcfcfb", strokeWidth=2).encode(
        x=alt.X(
            "major:O",
            title=None,
            sort=alt.EncodingSortField("version_major", op="min", order="ascending"),
            axis=alt.Axis(labelAngle=0),
        ),
        y=alt.Y(
            f"{_unit}:Q",
            stack="normalize" if _share else "zero",
            title=f"Share of {_unit} released" if _share else f"{_unit.capitalize()} released",
            axis=alt.Axis(grid=True, gridOpacity=0.3, format="%" if _share else "d"),
        ),
        color=alt.Color("gender:N", scale=GENDER_SCALE, sort=GENDER_ORDER, title="Gender"),
        order=alt.Order("gender_rank:Q"),
        tooltip=[
            alt.Tooltip("major:O", title="Major version"),
            "gender:N",
            alt.Tooltip(f"{_unit}:Q"),
            alt.Tooltip("share:Q", format=".0%", title="Share"),
        ],
    ).properties(width="container", height=280)


@app.cell
def _(mo):
    mo.md("""
    ## Weapon × move type
    """)


@app.cell
def _(alt, filtered):
    _grid = filtered.group_by("weapon", "move_type").len("heroes")
    _base = alt.Chart(_grid).encode(
        x=alt.X("move_type:N", title=None, axis=alt.Axis(orient="top", labelAngle=0)),
        y=alt.Y("weapon:N", title=None, sort=alt.EncodingSortField("heroes", op="sum", order="descending")),
    )
    (
        _base.mark_rect(cornerRadius=4, stroke="#fcfcfb", strokeWidth=2).encode(
            color=alt.Color("heroes:Q", scale=alt.Scale(scheme="blues"), title="Heroes"),
            tooltip=["weapon:N", "move_type:N", "heroes:Q"],
        )
        + _base.mark_text(fontSize=11).encode(
            text="heroes:Q",
            color=alt.condition("datum.heroes > 60", alt.value("white"), alt.value("#0b0b0b")),
        )
    ).properties(width="container", height=340)


@app.cell
def _(mo):
    mo.md("""
    ## Heroes per game
    Uses `entry`, the hero's primary game; `appears_in` lists every game for Duo/Harmonized heroes.
    """)


@app.cell
def _(alt, filtered):
    _per_game = filtered.group_by("entry").len("heroes")
    alt.Chart(_per_game).mark_bar(color="#2a78d6", cornerRadiusEnd=4).encode(
        x=alt.X("heroes:Q", title="Heroes", axis=alt.Axis(grid=True, gridOpacity=0.3)),
        y=alt.Y("entry:N", title=None, sort="-x"),
        tooltip=["entry:N", "heroes:Q"],
    ).properties(width="container", height=alt.Step(18))


@app.cell
def _(mo):
    mo.md("""
    ## SQL
    `mo.sql` runs DuckDB directly on the `heroes` DataFrame. Edit the query freely.
    """)


@app.cell
def _(heroes, mo):
    availability_counts = mo.sql(
        f"""
        SELECT tag AS availability, count(*) AS heroes
        FROM (SELECT unnest(availability) AS tag FROM heroes)
        GROUP BY ALL
        ORDER BY heroes DESC
        """
    )


if __name__ == "__main__":
    app.run()
