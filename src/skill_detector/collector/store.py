"""Files on the SSD: day folders, atomic gzip writers, text indexes, runs.csv.

landing/date=YYYY-MM-DD/<source>/<name>.jsonl.gz   written as .tmp, renamed when complete
landing/date=YYYY-MM-DD/manifest.json              per-source status of that run
landing/date=YYYY-MM-DD/_COMPLETE                  written LAST; later steps skip days without it
state/<source>_text_ids.txt.gz                     ids whose ad text we already saved
runs.csv                                           one row per run and source
"""

from __future__ import annotations

import csv
import gzip
import json
import os
import shutil
from datetime import date, datetime
from pathlib import Path
from statistics import median


def _atomic_write_bytes(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(data)
    os.replace(tmp, path)


class GzJsonl:
    """Write one JSON object per line into <path>.tmp; rename to <path> only on success."""

    def __init__(self, path: Path):
        self.path = path
        self.tmp = path.with_name(path.name + ".tmp")
        self.count = 0
        self._fh = None

    def __enter__(self) -> GzJsonl:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._fh = gzip.open(self.tmp, "wt", encoding="utf-8", compresslevel=6)
        return self

    def write(self, obj: dict) -> None:
        self._fh.write(json.dumps(obj, ensure_ascii=False, separators=(",", ":")) + "\n")
        self.count += 1

    def __exit__(self, exc_type, exc, tb) -> None:
        self._fh.close()
        if exc_type is None:
            os.replace(self.tmp, self.path)
        else:
            self.tmp.unlink(missing_ok=True)


class Day:
    def __init__(self, root: Path, day: date):
        self.root = root
        self.day = day
        self.dir = root / "landing" / f"date={day.isoformat()}"

    def is_complete(self) -> bool:
        return (self.dir / "_COMPLETE").exists()

    def reset(self) -> None:
        """Remove a half-written folder from an earlier, broken run of the same day."""
        if self.dir.exists() and not self.is_complete():
            shutil.rmtree(self.dir)

    def writer(self, source: str, name: str) -> GzJsonl:
        return GzJsonl(self.dir / source / f"{name}.jsonl.gz")

    def finish(self, manifest: dict, complete: bool) -> None:
        _atomic_write_bytes(
            self.dir / "manifest.json",
            json.dumps(manifest, ensure_ascii=False, indent=1).encode("utf-8"),
        )
        if complete:
            _atomic_write_bytes(self.dir / "_COMPLETE", b"")


class TextIndex:
    """Ids whose full ad text is saved. Kept to ids still listed today, so it never grows
    past the number of live ads (pre-mortem rule: no state file that only grows)."""

    def __init__(self, root: Path, source: str):
        self.path = root / "state" / f"{source}_text_ids.txt.gz"

    def load(self) -> set[str]:
        if not self.path.exists():
            return set()
        with gzip.open(self.path, "rt", encoding="utf-8") as fh:
            return {line.rstrip("\n") for line in fh if line.strip()}

    def save(self, ids: set[str]) -> None:
        data = gzip.compress("".join(i + "\n" for i in sorted(ids)).encode("utf-8"))
        _atomic_write_bytes(self.path, data)


RUN_FIELDS = [
    "run_id",
    "day",
    "source",
    "started_utc",
    "finished_utc",
    "status",
    "items",
    "expected",
    "new_texts",
    "pending_texts",
    "errors",
    "collector_version",
    "note",
]


def append_run(root: Path, row: dict) -> None:
    path = root / "runs.csv"
    root.mkdir(parents=True, exist_ok=True)
    new = not path.exists()
    with path.open("a", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=RUN_FIELDS, extrasaction="ignore")
        if new:
            w.writeheader()
        w.writerow(row)


def usual_minutes(root: Path, source: str, runs: int = 7) -> float | None:
    """Median minutes of this source's last 7 ok/warn runs; None with fewer than 3 runs."""
    path = root / "runs.csv"
    if not path.exists():
        return None
    took = []
    with path.open(newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            if r["source"] == source and r["status"] in ("ok", "warn") and r["finished_utc"]:
                start, end = (datetime.fromisoformat(r[k]) for k in ("started_utc", "finished_utc"))
                took.append((end - start).total_seconds() / 60)
    return median(took[-runs:]) if len(took) >= 3 else None


def last_ok_items(root: Path, source: str) -> int | None:
    """Items of the latest ok/warn run of this source (for the day-to-day shape check)."""
    path = root / "runs.csv"
    if not path.exists():
        return None
    last = None
    with path.open(newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            if row["source"] == source and row["status"] in ("ok", "warn") and row["items"]:
                last = int(row["items"])
    return last
