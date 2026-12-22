"""One collector run: every source in turn, then manifest + _COMPLETE, then text indexes.

python -m skill_detector.collector [--day YYYY-MM-DD] [--only ba,arbeitnow] [--force]
Exit code 1 if any source ended in "error" (systemd then shows the unit as failed).
"""

from __future__ import annotations

import argparse
import sys
import time
import uuid
from datetime import UTC, date, datetime
from pathlib import Path

from .. import COLLECTOR_VERSION
from . import adzuna, arbeitnow, ats, ba
from . import config as C
from .http import make_get
from .store import Day, TextIndex, append_run, last_ok_items, usual_minutes

SOURCES = {
    "ba": ba.collect,
    "arbeitnow": arbeitnow.collect,
    "ats": ats.collect,
    "adzuna": adzuna.collect,
}
DROP_WARN = 0.5  # fewer than half of the last good run's items -> warn
SLOW_WARN = 2.0  # more than twice the usual minutes (median of 7 runs) -> warn ...
SLOW_MIN_EXTRA = 2.0  # ... but only if at least 2 minutes longer (small sources jump around)


def _now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def today_utc() -> date:
    return datetime.now(UTC).date()


def _warn(stats: dict, note: str) -> None:
    stats["status"] = "warn"
    stats["note"] = f"{stats.get('note', '')}; {note}".strip("; ")


def run(
    root: Path,
    day: date,
    only: list[str] | None = None,
    force: bool = False,
    get=None,
    sleep=time.sleep,
) -> int:
    d = Day(root, day)
    if d.is_complete() and not force:
        print(f"{day} already complete - nothing to do (use --force to redo)")
        return 0
    if force and d.is_complete():
        (d.dir / "_COMPLETE").unlink()
    d.reset()
    get = get or make_get(sleep=sleep)
    run_id = uuid.uuid4().hex[:12]
    names = only or list(SOURCES)
    manifest = {
        "day": day.isoformat(),
        "run_id": run_id,
        "collector_version": COLLECTOR_VERSION,
        "started_utc": _now(),
        "partial": bool(only),
        "sources": {},
    }
    new_indexes: dict[str, set[str]] = {}
    failed = False
    for name in names:
        started = _now()
        index = TextIndex(root, name)
        print(f"[{started}] {name}: start", flush=True)
        try:
            kwargs = {"sleep": sleep}
            stats, new_index = SOURCES[name](get, d, index.load(), **kwargs)
        except Exception as e:  # a source failing must not hide the others
            stats, new_index = {"status": "error", "items": 0, "note": repr(e)[:500]}, None
        # shape check: a sudden drop usually means a broken search, not a real market change
        before = last_ok_items(root, name)
        if stats["status"] == "ok" and before and stats["items"] < before * DROP_WARN:
            _warn(stats, f"items {stats['items']} < half of last run ({before})")
        # getting slower comes before breaking (pre-mortem L3)
        finished = _now()
        took = (
            datetime.fromisoformat(finished) - datetime.fromisoformat(started)
        ).total_seconds() / 60
        usual = usual_minutes(root, name)
        if (
            stats["status"] in ("ok", "warn")
            and usual is not None
            and took > usual * SLOW_WARN
            and took - usual > SLOW_MIN_EXTRA
        ):
            _warn(stats, f"slow: {took:.0f} min, usually {usual:.0f} min")
        if stats["status"] == "error":
            failed = True
        elif new_index is not None:
            new_indexes[name] = new_index
        append_run(
            root,
            {
                "run_id": run_id,
                "day": day.isoformat(),
                "source": name,
                "started_utc": started,
                "finished_utc": finished,
                "collector_version": COLLECTOR_VERSION,
                **{k: v for k, v in stats.items() if k != "leaves"},
            },
        )
        manifest["sources"][name] = stats
        print(
            f"[{_now()}] {name}: {stats['status']} items={stats.get('items')} "
            f"new_texts={stats.get('new_texts', 0)} {stats.get('note', '')}",
            flush=True,
        )
    manifest["finished_utc"] = _now()
    # a partial (--only) run is for testing: it never counts as a complete day
    d.finish(manifest, complete=not only)
    # indexes only after the day's files are final: a crash before this re-fetches, never loses.
    # A partial day is deleted by the next real run, so its texts must not count as saved.
    if not only:
        for name, ids in new_indexes.items():
            TextIndex(root, name).save(ids)
    return 1 if failed else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Skill Detector daily collector")
    ap.add_argument(
        "--day",
        type=date.fromisoformat,
        default=today_utc(),
        help="UTC day folder to write (default: today in UTC)",
    )
    ap.add_argument("--only", help="comma list of sources (test runs; day not marked complete)")
    ap.add_argument("--force", action="store_true", help="redo a day that is already complete")
    ap.add_argument("--root", type=Path, default=C.DATA_ROOT)
    a = ap.parse_args(argv)
    only = [s for s in a.only.split(",") if s] if a.only else None
    if only and set(only) - set(SOURCES):
        ap.error(f"unknown source(s): {set(only) - set(SOURCES)}")
    return run(a.root, a.day, only=only, force=a.force)


if __name__ == "__main__":
    sys.exit(main())
