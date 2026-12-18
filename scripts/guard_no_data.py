"""Leak guard: stop job-ad data, big files and secrets from entering the repository.

Used twice with the same rules:
  * pre-commit (on the PC, before every commit):  python scripts/guard_no_data.py FILE ...
  * CI (on GitHub, after every push):             python scripts/guard_no_data.py --all

Exit code 0 = clean, 1 = at least one file blocked. Output is plain ASCII (Windows console safe).
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path, PurePosixPath

# File types that only ever hold data in this project.
BLOCKED_SUFFIXES = {
    ".gz",
    ".parquet",
    ".csv",
    ".tsv",
    ".jsonl",
    ".ndjson",
    ".db",
    ".sqlite",
    ".duckdb",
    ".xlsx",
    ".xls",
    ".pkl",
    ".pickle",
    ".feather",
    ".arrow",
    ".zip",
    ".7z",
    ".tar",
}
# Top-level folders that hold data (the code folders src/skill_detector/bronze etc. are fine).
DATA_DIRS = {"data", "landing", "bronze", "silver", "gold"}
FIXTURE_DIR = PurePosixPath("tests/fixtures")
MAX_BYTES = 1_000_000  # 1 MB: no source or doc file in this repo should be bigger
MAX_FIXTURE_BYTES = 50_000  # 50 KB: fixtures are small, invented examples
# A real BA job-ad record carries its ad number: "refnr" (old API) or "referenznummer" (v6 API,
# found in M1 - the guard missed it before). Many of them in one file = a data dump.
AD_MARKERS = (b'"refnr"', b'"referenznummer"')
MAX_AD_MARKERS = 20
# Built from pieces so this file does not contain the marker text itself (it would block itself).
_KEY = b" PRIVATE" + b" KEY"
SECRET_MARKERS = tuple(b"-----BEGIN " + kind + _KEY for kind in (b"RSA", b"OPENSSH", b"EC"))
SECRET_MARKERS += (b"-----BEGIN" + _KEY,)


def check_file(rel: PurePosixPath, size: int, head: bytes) -> list[str]:
    """Return the reasons why this file must not be committed (empty list = allowed)."""
    reasons = []
    name = rel.name.lower()
    in_fixtures = rel.parts[: len(FIXTURE_DIR.parts)] == FIXTURE_DIR.parts

    if rel.parts and rel.parts[0].lower() in DATA_DIRS:
        reasons.append(f"inside data folder '{rel.parts[0]}/'")
    if any(name.endswith(s) for s in BLOCKED_SUFFIXES):
        reasons.append("data file type")
    if name == ".env" or name.startswith(".env."):
        reasons.append("environment file (secrets)")
    if name.endswith(".json") and not in_fixtures:
        reasons.append(".json outside tests/fixtures/")
    if size > MAX_BYTES:
        reasons.append(f"too big ({size:,} bytes > {MAX_BYTES:,})")
    elif in_fixtures and size > MAX_FIXTURE_BYTES:
        reasons.append(f"fixture too big ({size:,} bytes > {MAX_FIXTURE_BYTES:,})")
    if max(head.count(m) for m in AD_MARKERS) > MAX_AD_MARKERS:
        reasons.append(f"looks like a job-ad dump (> {MAX_AD_MARKERS} 'refnr' records)")
    if any(m in head for m in SECRET_MARKERS):
        reasons.append("private key")
    return reasons


def check_paths(paths: list[Path], root: Path) -> list[tuple[str, list[str]]]:
    blocked = []
    for p in paths:
        p = p if p.is_absolute() else root / p
        if not p.is_file():
            continue
        rel = PurePosixPath(p.resolve().relative_to(root.resolve()).as_posix())
        size = p.stat().st_size
        head = p.read_bytes()[: MAX_BYTES + 1]
        reasons = check_file(rel, size, head)
        if reasons:
            blocked.append((str(rel), reasons))
    return blocked


def tracked_files(root: Path) -> list[Path]:
    out = subprocess.run(["git", "ls-files", "-z"], cwd=root, capture_output=True, check=True)
    return [root / f for f in out.stdout.decode().split("\0") if f]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("files", nargs="*", type=Path, help="files to check (pre-commit passes them)")
    ap.add_argument("--all", action="store_true", help="check every file tracked by git (CI)")
    args = ap.parse_args(argv)

    root = Path(__file__).resolve().parent.parent
    files = tracked_files(root) if args.all else args.files
    blocked = check_paths(files, root)
    if not blocked:
        print(f"guard_no_data: OK ({len(files)} files checked)")
        return 0
    print(f"guard_no_data: BLOCKED {len(blocked)} file(s) - data and secrets never go into git:")
    for rel, reasons in blocked:
        print(f"  - {rel}: {'; '.join(reasons)}")
    print("Fix: remove the file from the commit (git restore --staged <file>). See AGENTS.md.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
