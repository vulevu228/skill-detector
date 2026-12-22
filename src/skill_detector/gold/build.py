"""Gold: how many jobs ask for a skill - per source, week and city. Aggregates only.

gold/skill_week/week=YYYY-MM-DD.parquet   NEW jobs of that week (Monday, UTC) - the trend table
gold/skill_open.parquet                   all jobs open on the newest day - the "now" table

How jobs are counted:
- per source, never summed: the same job can be on several boards
- the same company + title counts ONCE per area: once for Germany, once in each city
- shares use only jobs with a saved ad text (`jobs_with_text`); `jobs_total` shows the coverage
- German places only: BA also lists jobs in Austria and Switzerland (about 4 %), career pages
  and Arbeitnow also London, Paris, ... (see `_german_only`)
- ads already online on the first collection day are not "new", so they are not in skill_week
"""

from __future__ import annotations

import os
from datetime import date, timedelta
from pathlib import Path

import polars as pl

from ..silver.build import _norm, load_state
from ..skills.scan import skills_dir
from ..skills.wordlist import GROUP_OF, WORDLIST_VERSION

COUNTRY = "Germany"
REDO_WEEKS = 3  # texts can arrive some days after the ad: the newest weeks are redone daily
MIN_BA_ADS = 3  # a place name counts as German if BA lists it with a 5-digit postcode this often
ENGLISH = {
    "munich": "münchen",
    "cologne": "köln",
    "nuremberg": "nürnberg",
    "hanover": "hannover",
    "frankfurt": "frankfurt am main",
}
STATES = [
    "BADEN_WUERTTEMBERG",
    "BAYERN",
    "BERLIN",
    "BRANDENBURG",
    "BREMEN",
    "HAMBURG",
    "HESSEN",
    "MECKLENBURG_VORPOMMERN",
    "NIEDERSACHSEN",
    "NORDRHEIN_WESTFALEN",
    "RHEINLAND_PFALZ",
    "SAARLAND",
    "SACHSEN",
    "SACHSEN_ANHALT",
    "SCHLESWIG_HOLSTEIN",
    "THUERINGEN",
]
KEY = ["source", "ad_id"]


def _short(col: str) -> pl.Expr:
    """'Berlin, Berlin, Germany' -> 'berlin'; 'Nürnberg, Mittelfranken' -> 'nürnberg'."""
    return (
        pl.col(col).cast(pl.String).str.split(",").list.first().str.strip_chars().str.to_lowercase()
    )


def _places(open_file: Path) -> pl.DataFrame:
    """German place names as BA writes them: short -> city (the most common full name)."""
    ba = (
        pl.read_parquet(open_file, columns=["source", "city", "plz"])
        .with_columns(pl.all().cast(pl.String))
        .filter((pl.col("source") == "ba") & pl.col("plz").str.contains(r"^\d{5}$"))
        .group_by("city")
        .len()
        .filter(pl.col("len") >= MIN_BA_ADS)
        .with_columns(_short("city").alias("short"))
    )
    return (
        ba.sort("len", "city", descending=[True, False])
        .unique("short", keep="first")
        .select("short", pl.col("city").alias("de_city"))
    )


def _german_only(ads: pl.DataFrame, places: pl.DataFrame) -> pl.DataFrame:
    """BA ads keep their city; other sources get BA's spelling, foreign places go.

    BA ads need a German state; without one the postcode decides, then the city name.
    BA ads with no place at all (about 1 %) stay in: nearly all BA jobs are German.
    """
    ads = (
        ads.with_columns(pl.col("source", "city", "plz", "region").cast(pl.String))
        .with_columns(_short("city").replace(ENGLISH).alias("short"))
        .join(places, on="short", how="left")
    )
    is_ba = pl.col("source") == "ba"
    ba_german = pl.coalesce(
        pl.col("region").is_in(STATES),
        pl.col("plz").str.contains(r"^\d{5}$"),
        pl.col("de_city").is_not_null() | pl.col("city").is_null(),
    )
    says_germany = pl.col("city").str.to_lowercase().str.contains(r"\b(?:germany|deutschland)\b")
    abroad = pl.col("city").str.contains(",") & ~says_germany
    return (
        ads.filter(
            pl.when(is_ba)
            .then(ba_german)
            .otherwise(says_germany | (pl.col("de_city").is_not_null() & ~abroad))
        )
        .with_columns(pl.when(is_ba).then("city").otherwise("de_city").alias("city"))
        .drop("short", "de_city", "plz", "region")
    )


def count_skills(ads: pl.DataFrame) -> pl.DataFrame:
    """ads: source, city, job (same value = same job), skills (null = no text saved yet)."""
    out = []
    for level in ("country", "city"):
        area = pl.lit(COUNTRY) if level == "country" else pl.col("city")
        a = ads.with_columns(area.alias("area")).filter(pl.col("area").is_not_null())
        by = ["source", "area"]
        has_text = pl.col("skills").is_not_null()
        base = a.group_by(by).agg(
            pl.col("job").n_unique().alias("jobs_total"),
            pl.col("job").filter(has_text).n_unique().alias("jobs_with_text"),
        )
        hits = (
            a.filter(has_text)
            .select(*by, "job", pl.col("skills").alias("skill"))
            .explode("skill")
            .drop_nulls("skill")
            .group_by(*by, "skill")
            .agg(pl.col("job").n_unique().alias("jobs_with_skill"))
        )
        out.append(hits.join(base, on=by).with_columns(pl.lit(level).alias("area_level")))
    return (
        pl.concat(out)
        .with_columns(
            pl.col("skill").replace_strict(GROUP_OF, return_dtype=pl.String).alias("skill_group"),
            (pl.col("jobs_with_skill") / pl.col("jobs_with_text") * 100)
            .round(2)
            .alias("share_pct"),
            pl.lit(WORDLIST_VERSION, pl.Int32).alias("wordlist_version"),
        )
        .select(
            "source",
            "area_level",
            "area",
            "skill_group",
            "skill",
            "jobs_with_skill",
            "jobs_with_text",
            "jobs_total",
            "share_pct",
            "wordlist_version",
        )
        .sort(
            "source",
            "area_level",
            "area",
            "jobs_with_skill",
            "skill",
            descending=[False, True, False, True, False],
        )
    )


def _write(df: pl.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    df.write_parquet(tmp)
    os.replace(tmp, path)


def _is_current(path: Path) -> bool:
    if not path.exists():
        return False
    v = pl.read_parquet(path, columns=["wordlist_version"])["wordlist_version"]
    return len(v) > 0 and v[0] == WORDLIST_VERSION


def _new_ads(root: Path, open_file: Path, start: date, end: date) -> pl.DataFrame:
    """Ads first seen from start to end, open or closed by now; `job` = company + title."""
    cols = [*KEY, "title", "company", "city", "plz", "region", "first_seen"]
    closed = sorted((root / "silver" / "ads_closed").glob("month=*/*.parquet"))
    parts = [
        pl.read_parquet(f, columns=cols)
        .filter(pl.col("first_seen").is_between(start, end))
        .with_columns(pl.col("source", "city").cast(pl.String))
        for f in [open_file, *closed]
        if f == open_file or date.fromisoformat(f.stem) >= start
    ]
    return (
        pl.concat(parts)
        .unique(subset=KEY, keep="first", maintain_order=True)  # open row before closed row
        .with_columns(pl.struct(_norm("company"), _norm("title")).hash().alias("job"))
        .drop("title", "company", "first_seen")
    )


def build_gold(root: Path) -> dict[str, int]:
    """(Re)build the newest weeks, any missing or outdated week, and the open-jobs table."""
    state = load_state(root)
    if not state:
        return {"weeks": 0, "rows_open": 0}
    open_file = root / "silver" / state["open_file"]
    last = date.fromisoformat(state["last_day"])
    days = sorted(
        date.fromisoformat(d.name.split("=", 1)[1])
        for d in (root / "bronze" / "list").glob("date=*")
        if not d.name.endswith(".tmp")
    )
    files = sorted(skills_dir(root).glob("date=*.parquet"))
    if not files:
        return {"weeks": 0, "rows_open": 0}
    skills = (
        pl.concat([pl.read_parquet(f) for f in files])
        .with_columns(pl.col("source").cast(pl.String))
        .unique(subset=KEY, keep="last", maintain_order=True)
    )
    places = _places(open_file)

    this_week = last - timedelta(days=last.weekday())
    week = days[0] - timedelta(days=days[0].weekday())
    built = 0
    while week <= this_week:
        path = root / "gold" / "skill_week" / f"week={week.isoformat()}.parquet"
        end = week + timedelta(days=6)
        start = max(week, days[0] + timedelta(days=1))  # first day = old ads, not new ones
        covered = sum(start <= d <= end for d in days)
        recent = week > this_week - timedelta(weeks=REDO_WEEKS)
        if covered and (recent or not _is_current(path)):
            ads = _german_only(_new_ads(root, open_file, start, end), places)
            table = count_skills(ads.join(skills, on=KEY, how="left"))
            _write(
                table.with_columns(
                    pl.lit(week).alias("week"), pl.lit(covered, pl.Int32).alias("days_covered")
                ),
                path,
            )
            built += 1
        week += timedelta(weeks=1)

    now = pl.read_parquet(open_file, columns=[*KEY, "city", "plz", "region", "dup_group"]).rename(
        {"dup_group": "job"}
    )
    table = count_skills(_german_only(now, places).join(skills, on=KEY, how="left"))
    _write(table.with_columns(pl.lit(last).alias("as_of")), root / "gold" / "skill_open.parquet")
    return {"weeks": built, "rows_open": table.height}
