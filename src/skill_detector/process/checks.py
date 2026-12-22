"""Shape check of one bronze day (pre-mortem L6): is the data right, not just the exit code?

Per source that ran ok: rows there at all, as many rows as the collector saved, row count
within 30 % of the day before, and the fields every later step needs are filled.
Limits are far above the normal share of empty values (BA on 2026-12-22: title 0.45 %,
company 0.11 %, city 1.88 % empty), so a hit means a source changed its format.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

import polars as pl

MAX_EMPTY = {"title": 0.05, "company": 0.05, "city": 0.10}  # share of rows
MAX_EMPTY_ONLY = {"ba": {"field": 0.05}}
MAX_EMPTY_TEXT = 0.05
MAX_CHANGE = 0.30  # rows vs the day before ...
MIN_CHANGE = 100  # ... and at least this many ads (small sources jump around)
MIN_KEPT = 0.95  # bronze rows vs items the collector reported


def _empty(col: str) -> pl.Expr:
    return (pl.col(col).is_null() | (pl.col(col).str.strip_chars() == "")).sum().alias(col)


def _count(root: Path, table: str, day: date, cols: list[str]) -> dict[str, dict[str, int]]:
    """{source: {"rows": n, col: empty values}}, read part by part to keep memory flat."""
    out: dict[str, dict[str, int]] = {}
    for f in sorted((root / "bronze" / table / f"date={day.isoformat()}").glob("*.parquet")):
        df = pl.read_parquet(f, columns=["source", *cols])
        for r in df.group_by("source").agg(pl.len().alias("rows"), *map(_empty, cols)).to_dicts():
            total = out.setdefault(r.pop("source"), {})
            for k, v in r.items():
                total[k] = total.get(k, 0) + v
    return out


def check_day(
    root: Path, day: date, sources: dict[str, dict], before: date | None
) -> tuple[list[str], set[str]]:
    """Problems found, and the sources whose LIST cannot be trusted that day.

    `sources` = manifest entries of the sources that ran ok. A source with a broken list must
    not count its missing ads as gone, otherwise a format change would close thousands of ads.
    """
    problems: list[str] = []
    distrust: set[str] = set()
    cols = [*MAX_EMPTY, "field"]
    lists = _count(root, "list", day, cols)
    lists_before = _count(root, "list", before, []) if before else {}
    texts = _count(root, "text", day, ["text"])
    for name in sorted(set(sources) - {"adzuna"}):  # adzuna = summary numbers, no ads
        got = lists.get(name, {"rows": 0})
        rows, items = got["rows"], sources[name].get("items")
        prev = lists_before.get(name, {}).get("rows")
        if not rows:
            if items or prev:
                problems.append(f"{name}: no ads in the list although the run was ok")
                distrust.add(name)
            continue
        if items and rows < items * MIN_KEPT:
            problems.append(f"{name}: only {rows:,} of {items:,} collected ads are usable")
            distrust.add(name)
        if prev and abs(rows - prev) > max(prev * MAX_CHANGE, MIN_CHANGE):
            problems.append(f"{name}: {rows:,} ads listed, {prev:,} the day before (over 30 %)")
            if rows < prev:
                distrust.add(name)
        for col, limit in {**MAX_EMPTY, **MAX_EMPTY_ONLY.get(name, {})}.items():
            if got[col] > rows * limit:
                problems.append(
                    f"{name}: {col} is empty in {got[col] / rows:.0%} of ads (limit {limit:.0%})"
                )
        t = texts.get(name)
        if t and t["text"] > t["rows"] * MAX_EMPTY_TEXT:
            problems.append(f"{name}: {t['text'] / t['rows']:.0%} of new ad texts are empty")
    return problems, distrust
