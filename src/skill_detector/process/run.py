"""Daily processing on the Pi 5 (07:00 Berlin): new COMPLETE landing days -> bronze -> silver,
then skills found in the new ad texts (word list) and the gold tables.

python -m skill_detector.process [--root PATH] [--rebuild]
Days are applied oldest first; a day without _COMPLETE is never touched (the collector may
still be writing it). --rebuild deletes bronze + silver and replays every complete day.
Exit code 1 if the shape check (checks.py) found a problem: the day is still processed, but
systemd shows the unit as failed and the 09:00 health report picks it up.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import time
from datetime import date
from pathlib import Path

import polars as pl

from ..bronze.build import build_day
from ..collector import config as C
from ..gold.build import build_gold
from ..silver.build import load_state, update_day
from ..skills.scan import scan_new_texts
from .checks import check_day


def complete_days(root: Path) -> list[date]:
    days = []
    for d in sorted((root / "landing").glob("date=*")):
        if (d / "_COMPLETE").exists():
            days.append(date.fromisoformat(d.name.split("=", 1)[1]))
    return days


def ok_sources(root: Path, day: date) -> dict[str, dict]:
    """Sources whose run that day was ok/warn: only their missing ads count as 'missed'."""
    m = json.loads(
        (root / "landing" / f"date={day.isoformat()}" / "manifest.json").read_text(encoding="utf-8")
    )
    return {n: st for n, st in m["sources"].items() if st.get("status") in ("ok", "warn")}


def import_hsj(root: Path) -> None:
    """One-time: HamburgStudentJobs history (jsonl.gz from scripts/import_hsj_history.py)."""
    src = root / "hsj_history" / "hsj_ads.jsonl.gz"
    dst = root / "silver" / "hsj_ads.parquet"
    if src.exists() and (not dst.exists() or dst.stat().st_mtime < src.stat().st_mtime):
        df = pl.read_ndjson(src, infer_schema_length=None)
        df = df.with_columns(pl.col("first_day", "last_day").str.to_date())
        dst.parent.mkdir(parents=True, exist_ok=True)
        df.write_parquet(dst)
        print(f"hsj history: {df.height} ads -> {dst}", flush=True)


def run(root: Path, rebuild: bool = False) -> int:
    if rebuild:
        for layer in ("bronze", "silver"):
            shutil.rmtree(root / layer, ignore_errors=True)
    state = load_state(root)
    last = date.fromisoformat(state["last_day"]) if state.get("last_day") else None
    todo = [d for d in complete_days(root) if last is None or d > last]
    if not todo:
        print(f"nothing to do (silver is at {last})", flush=True)
    problems = 0
    for day in todo:
        t = time.time()
        counts = build_day(root, day)
        sources = ok_sources(root, day)
        found, distrust = check_day(root, day, sources, last)
        for p in found:
            print(f"{day}: CHECK {p}", flush=True)
        problems += len(found)
        res = update_day(root, day, set(sources) - distrust)
        last = day
        print(
            f"{day}: bronze list={counts['list']:,} text={counts['text']:,} | silver "
            f"open={res['open_ads']:,} new={res['new_today']:,} "
            f"back={res['reopened_today']:,} closed={res['closed_today']:,} "
            f"texts={res['texts_today']:,} "
            f"({time.time() - t:.0f} s)",
            flush=True,
        )
    import_hsj(root)
    t = time.time()
    texts = scan_new_texts(root)
    t2 = time.time()
    gold = build_gold(root)
    print(
        f"skills: {texts:,} new texts searched ({t2 - t:.0f} s) | gold: {gold['weeks']} weeks, "
        f"{gold['rows_open']:,} rows for open jobs ({time.time() - t2:.0f} s)",
        flush=True,
    )
    return 1 if problems else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Skill Detector daily processing")
    ap.add_argument("--root", type=Path, default=C.DATA_ROOT)
    ap.add_argument("--rebuild", action="store_true", help="drop bronze+silver, replay all days")
    a = ap.parse_args(argv)
    return run(a.root, rebuild=a.rebuild)


if __name__ == "__main__":
    sys.exit(main())
