"""Bronze: one complete landing day -> two Parquet tables with ONE schema for all sources.

bronze/list/date=YYYY-MM-DD/part-NNN.parquet   every ad listed that day (one row per source+ad)
bronze/text/date=YYYY-MM-DD/part-NNN.parquet   ad texts saved that day (raw text, not cleaned)

Rows are read line by line and written in parts of BATCH rows, so memory stays flat
whatever the day's size (Pi 5 cap: 500 MB).
"""

from __future__ import annotations

import gzip
import json
import shutil
from collections.abc import Callable, Iterator
from datetime import UTC, date, datetime
from pathlib import Path

import polars as pl

BATCH = 25_000

LIST_SCHEMA = {
    "source": pl.String,
    "ad_id": pl.String,
    "day": pl.Date,
    "title": pl.String,
    "company": pl.String,
    "city": pl.String,
    "plz": pl.String,
    "region": pl.String,
    "lat": pl.Float64,
    "lon": pl.Float64,
    "posted": pl.Date,
    "field": pl.String,
    "occupation": pl.String,
    "occupations": pl.List(pl.String),
    "contract": pl.String,
    "pay_kind": pl.String,
    "pay_fixed": pl.Float64,
    "pay_from": pl.Float64,
    "pay_to": pl.Float64,
    "minijob": pl.Boolean,
    "remote": pl.Boolean,
    "tags": pl.List(pl.String),
    "employer_hash": pl.String,
    "url": pl.String,
    "cv": pl.Int32,
}
TEXT_SCHEMA = {
    "source": pl.String,
    "ad_id": pl.String,
    "day": pl.Date,
    "text": pl.String,
    "occupation_id": pl.String,
    "homeoffice": pl.String,
    "partner": pl.String,
    "cv": pl.Int32,
}


def _date(v) -> date | None:
    """ISO date/time string, epoch seconds or epoch milliseconds -> date (UTC)."""
    if v in (None, ""):
        return None
    if isinstance(v, int | float):
        secs = v / 1000 if v > 10_000_000_000 else v
        return datetime.fromtimestamp(secs, UTC).date()
    try:
        return date.fromisoformat(str(v)[:10])
    except ValueError:
        return None


def _num(v) -> float | None:
    try:
        return float(v) if v not in (None, "") else None
    except (TypeError, ValueError):
        return None


def _str(v) -> str | None:
    return None if v in (None, "") else str(v)


# --- one mapper per source and file: raw landing row -> bronze row ------------------------------
def ba_list(r: dict, day: date) -> dict:
    loc = (r.get("stellenlokationen") or [{}])[0] or {}
    adr = loc.get("adresse") or {}
    return {
        "source": "ba",
        "ad_id": r.get("referenznummer"),
        "day": day,
        "title": r.get("stellenangebotsTitel"),
        "company": r.get("firma"),
        "city": adr.get("ort"),
        "plz": _str(adr.get("plz")),
        "region": adr.get("region"),
        "lat": _num(loc.get("breite")),
        "lon": _num(loc.get("laenge")),
        "posted": _date(r.get("datumErsteVeroeffentlichung")),
        "field": r.get("_field"),
        "occupation": r.get("hauptberuf"),
        "occupations": r.get("alleBerufe"),
        "contract": r.get("vertragsdauer"),
        "pay_kind": r.get("verguetungsangabe"),
        "pay_fixed": _num(r.get("festgehalt")),
        "pay_from": _num(r.get("gehaltsspanneVon")),
        "pay_to": _num(r.get("gehaltsspanneBis")),
        "minijob": r.get("istGeringfuegigeBeschaeftigung"),
        "employer_hash": r.get("arbeitgeberKundennummerHash"),
        "url": None,  # always .../jobsuche/jobdetail/<ad_id>: rebuilt in gold, saves memory
        "cv": r.get("_cv"),
    }


def ba_text(r: dict, day: date) -> dict:
    return {
        "source": "ba",
        "ad_id": r.get("referenznummer"),
        "day": day,
        "text": r.get("stellenangebotsBeschreibung"),
        "occupation_id": _str(r.get("hauptberufId")),
        "homeoffice": _str(r.get("homeofficetyp") or r.get("homeofficemoeglich")),
        "partner": r.get("allianzpartnerName"),
        "cv": r.get("_cv"),
    }


def arbeitnow_list(r: dict, day: date) -> dict:
    return {
        "source": "arbeitnow",
        "ad_id": r.get("slug"),
        "day": day,
        "title": r.get("title"),
        "company": r.get("company_name"),
        "city": r.get("location"),
        "posted": _date(r.get("created_at")),
        "remote": r.get("remote"),
        "tags": r.get("tags"),
        "url": r.get("url"),
        "cv": r.get("_cv"),
    }


def arbeitnow_text(r: dict, day: date) -> dict:
    return {
        "source": "arbeitnow",
        "ad_id": r.get("slug"),
        "day": day,
        "text": r.get("description"),
        "cv": r.get("_cv"),
    }


def ats_list(r: dict, day: date) -> dict:
    posted = (
        r.get("published_at") or r.get("created_at") or r.get("released") or r.get("updated_at")
    )
    return {
        "source": "ats",
        "ad_id": r.get("_id"),
        "day": day,
        "title": r.get("title"),
        "company": r.get("_company"),
        "city": _str(r.get("location")),
        "posted": _date(posted),
        "url": r.get("url"),
        "cv": r.get("_cv"),
    }


def _ats_raw_text(r: dict) -> str | None:
    """Pull the ad text out of whichever career-page system the posting came from."""
    if r.get("content"):  # Greenhouse (HTML, escaped)
        return r["content"]
    if r.get("descriptionPlain") or r.get("descriptionHtml"):  # Ashby / Lever
        parts = [r.get("descriptionPlain") or r.get("descriptionHtml")]
        for lst in r.get("lists") or []:  # Lever: requirements lists
            parts += [lst.get("text") or "", lst.get("content") or ""]
        parts.append(r.get("additionalPlain") or "")
        return "\n".join(p for p in parts if p)
    if r.get("jobDescriptions"):  # Personio
        return "\n".join(
            f"{d.get('name') or ''}\n{d.get('value') or ''}" for d in r["jobDescriptions"]
        )
    sections = (r.get("jobAd") or {}).get("sections") or {}  # SmartRecruiters
    if sections:
        return "\n".join(
            f"{(v or {}).get('title') or ''}\n{(v or {}).get('text') or ''}"
            for v in sections.values()
        )
    return None


def ats_text(r: dict, day: date) -> dict:
    return {
        "source": "ats",
        "ad_id": r.get("_id"),
        "day": day,
        "text": _ats_raw_text(r),
        "cv": r.get("_cv"),
    }


MAPPERS: dict[tuple[str, str], tuple[str, Callable[[dict, date], dict]]] = {
    ("ba", "list"): ("list", ba_list),
    ("ba", "details"): ("text", ba_text),
    ("arbeitnow", "list"): ("list", arbeitnow_list),
    ("arbeitnow", "details"): ("text", arbeitnow_text),
    ("ats", "list"): ("list", ats_list),
    ("ats", "details"): ("text", ats_text),
}


def _rows(path: Path) -> Iterator[dict]:
    with gzip.open(path, "rt", encoding="utf-8") as fh:
        for line in fh:
            if line.strip():
                yield json.loads(line)


def build_day(root: Path, day: date) -> dict[str, int]:
    """(Re)build bronze for one landing day. Returns rows written per table."""
    landing = root / "landing" / f"date={day.isoformat()}"
    if not (landing / "_COMPLETE").exists():
        raise FileNotFoundError(f"{landing} is missing or not complete - nothing to build")
    counts = {"list": 0, "text": 0}
    out_dirs = {t: root / "bronze" / t / f"date={day.isoformat()}" for t in counts}
    tmp_dirs = {t: d.with_name(d.name + ".tmp") for t, d in out_dirs.items()}
    for d in tmp_dirs.values():
        shutil.rmtree(d, ignore_errors=True)
        d.mkdir(parents=True)
    parts = {"list": 0, "text": 0}
    schemas = {"list": LIST_SCHEMA, "text": TEXT_SCHEMA}

    def flush(table: str, batch: list[dict]) -> None:
        if not batch:
            return
        df = pl.DataFrame(batch, schema=schemas[table], strict=False)
        df = df.filter(pl.col("ad_id").is_not_null())
        df.write_parquet(tmp_dirs[table] / f"part-{parts[table]:03d}.parquet")
        parts[table] += 1
        counts[table] += df.height

    for (source, name), (table, mapper) in MAPPERS.items():
        path = landing / source / f"{name}.jsonl.gz"
        if not path.exists():
            continue
        batch: list[dict] = []
        for r in _rows(path):
            batch.append(mapper(r, day))
            if len(batch) >= BATCH:
                flush(table, batch)
                batch = []
        flush(table, batch)
    # swap in atomically per table (a crash leaves the old version or nothing, never half)
    for t, d in out_dirs.items():
        shutil.rmtree(d, ignore_errors=True)
        tmp_dirs[t].rename(d)
    return counts
