"""Silver: one row per ad with first/last day seen; ads close after 2 missing complete days.

silver/ads_open/as_of=D.parquet               every ad still open after day D (latest attributes);
                                              _state.json names the current file, last 3 kept
silver/ads_closed/month=YYYY-MM/D.parquet     ads closed when day D was processed
silver/texts/date=D/part.parquet              cleaned ad texts saved on day D
silver/_state.json                            last processed day + counts

Rules (docs/milestones.md M2):
- key = (source, ad_id); attributes always from the newest day the ad was listed
- an ad missing from a complete day counts as "missed" only if its SOURCE was ok/warn that
  day (a failed source says nothing about its ads); 2 misses in a row -> closed
- closed ads keep last_seen = the last day they were listed
- a closed ad that is listed again is the SAME ad: first_seen and days_seen carry on and
  `reopened` counts the returns. Its old row stays in ads_closed (that folder is a log of
  closings), so "closed now" = ads_closed minus ads_open.
- dup_group = hash of normalised company + title; dup_rank 1 = the ad that counts for skills
  (BA first, then career pages, then Arbeitnow; within a source the oldest)
"""

from __future__ import annotations

import html
import json
import os
import re
from datetime import date, timedelta
from pathlib import Path

import polars as pl

CLOSE_AFTER_MISSES = 2
REOPEN_LOOKBACK_DAYS = 90  # closings older than this are not searched (keeps memory flat)
CATEGORY_COLS = ["source", "city", "plz", "region", "field", "occupation", "contract", "pay_kind"]
SOURCE_RANK = {"ba": 1, "ats": 2, "arbeitnow": 3}

_TAG = re.compile(r"<[^>]+>")
_BLOCK = re.compile(r"<(p|div|br|li|ul|ol|h\d|tr)\b[^>]*>", re.I)  # opening tags = new line
_SPACES = re.compile(r"[ \t\u00a0]+")
_LINES = re.compile(r"\n\s*\n+")
_MD = re.compile(r"(\*\*|__|^#+\s*)", re.M)


def clean_text(raw: str | None) -> str | None:
    """HTML / Markdown-ish ad text -> plain text with line breaks kept."""
    if not raw:
        return None
    t = html.unescape(html.unescape(raw))  # Greenhouse escapes twice
    t = _BLOCK.sub("\n", t)
    t = _TAG.sub(" ", t)
    t = _MD.sub("", t)
    t = _SPACES.sub(" ", t)
    t = "\n".join(line.strip() for line in t.splitlines())
    t = _LINES.sub("\n\n", t).strip()
    return t or None


def _norm(col: str) -> pl.Expr:
    """Lower case, gender tags like (m/w/d) and punctuation removed, spaces squeezed."""
    return (
        pl.col(col)
        .fill_null("")
        .str.to_lowercase()
        .str.replace_all(r"\((m|w|d|f|x|div|gn|all genders?)[^)]*\)", "")
        .str.replace_all(r"[^\p{L}\p{N} ]", " ")
        .str.replace_all(r"\s+", " ")
        .str.strip_chars()
    )


def _atomic_parquet(df: pl.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    df.write_parquet(tmp)
    os.replace(tmp, path)


def load_state(root: Path) -> dict:
    p = root / "silver" / "_state.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def _save_state(root: Path, state: dict) -> None:
    p = root / "silver" / "_state.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(json.dumps(state, indent=1), encoding="utf-8")
    os.replace(tmp, p)


def _closed_before(root: Path, day: date, keys: pl.DataFrame) -> pl.DataFrame:
    """Latest closing (last 90 days) of each ad in `keys`: what it had when it was closed."""
    oldest = day - timedelta(days=REOPEN_LOOKBACK_DAYS)
    found = []
    for f in sorted((root / "silver" / "ads_closed").glob("month=*/*.parquet")):
        # strictly before today: a crashed attempt of the same day may have left its file
        if not oldest <= date.fromisoformat(f.stem) < day:
            continue
        cols = ["source", "ad_id", "first_seen", "days_seen", "reopened", "closed_detected"]
        have = pl.read_parquet_schema(f)
        df = pl.read_parquet(f, columns=[c for c in cols if c in have])
        if "reopened" not in have:  # files written before 2026-12-22
            df = df.with_columns(pl.lit(0, pl.Int32).alias("reopened"))
        found.append(df.select(cols).join(keys, on=["source", "ad_id"], how="semi"))
    if not found:
        return keys.clear().with_columns(
            pl.lit(None, pl.Date).alias("old_first"),
            pl.lit(None, pl.Int32).alias("old_days"),
            pl.lit(None, pl.Int32).alias("old_reopened"),
        )
    return (
        pl.concat(found)
        .sort("closed_detected")
        .unique(subset=["source", "ad_id"], keep="last")
        .select(
            "source",
            "ad_id",
            pl.col("first_seen").alias("old_first"),
            pl.col("days_seen").alias("old_days"),
            pl.col("reopened").alias("old_reopened"),
        )
    )


def update_day(root: Path, day: date, ok_sources: set[str]) -> dict:
    """Apply one processed bronze day to silver. Days must come in order (checked)."""
    state = load_state(root)
    if state.get("last_day") and date.fromisoformat(state["last_day"]) >= day:
        raise ValueError(f"silver already has {state['last_day']}; refusing to apply {day} again")

    # read_parquet on the part files, not scan + unique: on 168,710 rows that was 606 MB vs
    # 213 MB (measured 2026-12-18; the Pi's cap is 500 MB)
    parts = sorted((root / "bronze" / "list" / f"date={day.isoformat()}").glob("*.parquet"))
    today = pl.concat([pl.read_parquet(f) for f in parts], rechunk=False)
    today = today.filter(pl.struct("source", "ad_id").is_first_distinct()).with_columns(
        pl.col(CATEGORY_COLS).cast(pl.Categorical)  # repeated values stored once: less memory
    )
    prev_name = state.get("open_file")
    prev = pl.read_parquet(root / "silver" / prev_name) if prev_name else None
    open_name = f"ads_open/as_of={day.isoformat()}.parquet"
    open_path = root / "silver" / open_name

    attrs = [c for c in today.columns if c not in ("source", "ad_id", "day")]
    seen_today = today.select(
        "source",
        "ad_id",
        *attrs,
        pl.lit(day).alias("last_seen"),
    )
    keys_today = today.select("source", "ad_id")
    reopened_today = 0
    del today
    if prev is None:
        merged = seen_today.with_columns(
            pl.lit(day).alias("first_seen"),
            pl.lit(1, pl.Int32).alias("days_seen"),
            pl.lit(0, pl.Int32).alias("missed"),
            pl.lit(0, pl.Int32).alias("reopened"),
        )
        closed = merged.clear()
    else:
        if "reopened" not in prev.columns:  # open file written before 2026-12-22
            prev = prev.with_columns(pl.lit(0, pl.Int32).alias("reopened"))
        book = prev.select("source", "ad_id", "first_seen", "days_seen", "reopened")
        back = _closed_before(
            root, day, keys_today.join(book, on=["source", "ad_id"], how="anti")
        )  # not open yesterday, but closed earlier -> the ad came back
        reopened_today = back.height
        listed = (
            seen_today.join(book, on=["source", "ad_id"], how="left")
            .join(back, on=["source", "ad_id"], how="left")
            .with_columns(
                pl.coalesce("first_seen", "old_first", pl.lit(day)).alias("first_seen"),
                (pl.coalesce("days_seen", "old_days", pl.lit(0)) + 1)
                .cast(pl.Int32)
                .alias("days_seen"),
                pl.lit(0, pl.Int32).alias("missed"),
                pl.coalesce("reopened", pl.col("old_reopened") + 1, pl.lit(0))
                .cast(pl.Int32)
                .alias("reopened"),
            )
            .drop("old_first", "old_days", "old_reopened")
        )
        gone = prev.join(keys_today, on=["source", "ad_id"], how="anti")
        del prev, book, seen_today
        gone = gone.with_columns(
            pl.when(pl.col("source").is_in(list(ok_sources)))
            .then(pl.col("missed") + 1)
            .otherwise(pl.col("missed"))
            .cast(pl.Int32)
            .alias("missed")
        )
        closed = gone.filter(pl.col("missed") >= CLOSE_AFTER_MISSES)
        still = gone.filter(pl.col("missed") < CLOSE_AFTER_MISSES)
        merged = pl.concat([listed, still.select(listed.columns)], how="vertical_relaxed")

    # duplicates across and within sources (same company + title). dup_group is a hash of the
    # normalised company + title: compare it only within one file (hashes may change between
    # Polars versions; it is recomputed every day). The order key is ONE number (source rank,
    # then first_seen; ties keep row order): no full-table sort, no struct rank - both cost too
    # much memory on the Pi (measured 2026-12-18).
    merged = (
        merged.drop("dup_group", "dup_rank", "dup_count", strict=False)
        .with_columns(
            pl.struct(_norm("company"), _norm("title")).hash().alias("dup_group"),
            (
                pl.col("source")
                .cast(pl.String)
                .replace_strict(SOURCE_RANK, default=9)
                .cast(pl.Int64)
                * 100_000
                + pl.col("first_seen").cast(pl.Int32)  # days since 1970
            ).alias("_order"),
        )
        .with_columns(
            pl.col("_order").rank("ordinal").over("dup_group").cast(pl.Int32).alias("dup_rank"),
            pl.len().over("dup_group").cast(pl.Int32).alias("dup_count"),
        )
        .drop("_order")
    )

    _atomic_parquet(merged, open_path)
    if closed.height:
        closed = closed.with_columns(pl.lit(day).alias("closed_detected"))
        _atomic_parquet(
            closed,
            root / "silver" / "ads_closed" / f"month={day:%Y-%m}" / f"{day.isoformat()}.parquet",
        )

    # cleaned texts of this day
    tparts = sorted((root / "bronze" / "text" / f"date={day.isoformat()}").glob("*.parquet"))
    texts = pl.concat([pl.read_parquet(f) for f in tparts]) if tparts else pl.DataFrame()
    n_texts = 0
    if texts.height:
        texts = (
            texts.with_columns(
                pl.col("text").map_elements(clean_text, return_dtype=pl.String).alias("text"),
            )
            .filter(pl.col("text").is_not_null())
            .unique(subset=["source", "ad_id"], keep="first")
        )
        texts = texts.with_columns(pl.col("text").str.len_chars().alias("text_chars"))
        _atomic_parquet(
            texts, root / "silver" / "texts" / f"date={day.isoformat()}" / "part.parquet"
        )
        n_texts = texts.height

    result = {
        "last_day": day.isoformat(),
        "open_ads": merged.height,
        "listed_today": keys_today.height,
        "new_today": int((merged["first_seen"] == day).sum()),
        "reopened_today": reopened_today,
        "closed_today": closed.height,
        "closed_total": int(state.get("closed_total", 0)) + closed.height,
        "texts_today": n_texts,
        "ok_sources": sorted(ok_sources),
        "open_file": open_name,
    }
    # written LAST: until then the state still names yesterday's open file, so a crash
    # anywhere above just redoes this day from the same starting point
    _save_state(root, result)
    for old in sorted((root / "silver" / "ads_open").glob("as_of=*.parquet"))[:-3]:
        old.unlink()
    return result
