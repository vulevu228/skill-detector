"""Skill finder v1: search every saved ad text with the word list.

silver/skills/v<N>/date=D.parquet    one row per ad text saved on day D: source, ad_id, skills
An ad with no skill found keeps an empty list: it still counts in "share of ads".
A new word-list version gets its own folder, filled from ALL saved texts; old ones are deleted.
"""

from __future__ import annotations

import os
import shutil
from pathlib import Path

import polars as pl

from .wordlist import SKILLS, WORDLIST_VERSION, Skill

BATCH = 3_000  # ad texts searched at once (memory on the Pi)


def _hit(s: Skill) -> pl.Expr:
    low = pl.col("low").str.replace_all(s.ignore, " ") if s.ignore else pl.col("low")
    tests = []
    if s.pattern:
        tests.append(low.str.contains(s.pattern))
    if s.exact:
        tests.append(pl.col("text").str.contains(s.exact))
    hit = tests[0] if len(tests) == 1 else tests[0] | tests[1]
    return pl.when(hit).then(pl.lit(s.name))


def find_skills(df: pl.DataFrame) -> pl.DataFrame:
    """df with a `text` column -> same rows, `text` replaced by `skills` (list of names)."""
    return (
        df.with_columns(pl.col("text").fill_null("").str.to_lowercase().alias("low"))
        .with_columns(pl.concat_list([_hit(s) for s in SKILLS]).list.drop_nulls().alias("skills"))
        .drop("text", "low")
    )


def skills_dir(root: Path) -> Path:
    return root / "silver" / "skills" / f"v{WORDLIST_VERSION}"


def scan_new_texts(root: Path) -> int:
    """Search every text day that has no result yet. Returns the number of texts searched."""
    out = skills_dir(root)
    out.mkdir(parents=True, exist_ok=True)
    done = 0
    for d in sorted((root / "silver" / "texts").glob("date=*")):
        dst = out / f"{d.name}.parquet"
        if dst.exists() or not (d / "part.parquet").exists():
            continue
        texts = pl.read_parquet(d / "part.parquet", columns=["source", "ad_id", "text"])
        found = pl.concat([find_skills(part) for part in texts.iter_slices(BATCH)])
        tmp = dst.with_name(dst.name + ".tmp")
        found.write_parquet(tmp)
        os.replace(tmp, dst)
        done += found.height
    for old in out.parent.iterdir():
        if old.name != out.name:
            shutil.rmtree(old)
    return done
