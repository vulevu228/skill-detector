"""One-time import: HamburgStudentJobs board history (git history of docs/data/jobs.json).

Each commit of jobs.json is one daily snapshot of the board. Output: one row per distinct ad
with its latest attributes plus first_day / last_day / days_seen (UTC commit dates).
Run on the PC, then copy the file to the Pi:  <out>/hsj_history/hsj_ads.jsonl.gz

python scripts/import_hsj_history.py --hsj-repo V:/Projects/GitHub-Projects/HamburgStudentJobs \
    --out C:/Users/<you>/skill-detector-data
The output is data: it must never be written inside this repository.
"""

from __future__ import annotations

import argparse
import gzip
import json
import os
import subprocess
import sys
from pathlib import Path


def snapshots(repo: Path, ref: str):
    log = subprocess.run(
        [
            "git",
            "-C",
            str(repo),
            "log",
            ref,
            "--format=%H %cd",
            "--date=format-local:%Y-%m-%d",
            "--",
            "docs/data/jobs.json",
        ],
        capture_output=True,
        text=True,
        check=True,
        env={**os.environ, "TZ": "UTC"},
    ).stdout.split("\n")
    for line in reversed([x for x in log if x.strip()]):  # oldest first
        sha, day = line.split()
        raw = subprocess.run(
            ["git", "-C", str(repo), "show", f"{sha}:docs/data/jobs.json"],
            capture_output=True,
            check=True,
        ).stdout
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            print(f"skip {sha[:7]} {day}: not valid JSON", file=sys.stderr)
            continue
        yield day, sha, data["jobs"] if isinstance(data, dict) else data


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--hsj-repo", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--ref", default="origin/main", help="git ref to read (fetch it first)")
    a = ap.parse_args(argv)
    here = Path(__file__).resolve().parent.parent
    if here in a.out.resolve().parents or a.out.resolve() == here:
        ap.error("--out is inside the skill-detector repo; data never goes there")
    ads: dict[str, dict] = {}
    days: set[str] = set()
    for day, sha, jobs in snapshots(a.hsj_repo, a.ref):
        days.add(day)
        for j in jobs:
            row = ads.get(j["id"])
            if row is None:
                row = ads[j["id"]] = {"first_day": day, "days": set(), "first_commit": sha[:7]}
            row.update({k: v for k, v in j.items() if k not in ("first_day", "days")})
            row["days"].add(day)
            row["last_day"] = day
    out = a.out / "hsj_history" / "hsj_ads.jsonl.gz"
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_name(out.name + ".tmp")
    with gzip.open(tmp, "wt", encoding="utf-8") as fh:
        for row in ads.values():
            row["days_seen"] = len(row["days"])
            row.pop("days")
            fh.write(json.dumps({"_source": "hsj_history", **row}, ensure_ascii=False) + "\n")
    tmp.replace(out)
    print(f"{len(ads)} ads from {len(days)} days ({min(days)} -> {max(days)}) -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
