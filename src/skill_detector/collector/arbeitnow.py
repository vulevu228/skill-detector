"""Arbeitnow job board (free, no key): full list daily, ad text only for new ads."""

from __future__ import annotations

import time
from collections.abc import Callable

from .. import COLLECTOR_VERSION
from . import config as C
from .http import Get
from .store import Day

SOURCE = "arbeitnow"
MAX_PAGES = 200  # safety stop; 2026-12-18 had 26 pages


def collect(
    get: Get, day: Day, have_text: set[str], sleep: Callable[[float], None] = time.sleep
) -> tuple[dict, set[str]]:
    seen: set[str] = set()
    new: set[str] = set()
    url: str | None = C.ARBEITNOW_URL
    pages = 0
    with day.writer(SOURCE, "list") as lst, day.writer(SOURCE, "details") as det:
        while url and pages < MAX_PAGES:
            d = get(url)
            pages += 1
            data = d.get("data") or []
            for j in data:
                slug = j.get("slug")
                if not slug or slug in seen:
                    continue
                seen.add(slug)
                lst.write(
                    {"_cv": COLLECTOR_VERSION, **{k: v for k, v in j.items() if k != "description"}}
                )
                if slug not in have_text:
                    det.write({"_cv": COLLECTOR_VERSION, **j})
                    new.add(slug)
            url = (d.get("links") or {}).get("next") if data else None
            if url:
                sleep(C.ARBEITNOW_PAUSE_S)
    problems = [f"stopped at {MAX_PAGES} pages"] if url else []
    stats = {
        "status": "warn" if problems else "ok",
        "items": len(seen),
        "expected": "",
        "new_texts": len(new),
        "pending_texts": 0,
        "errors": 0,
        "note": "; ".join(problems),
    }
    return stats, (have_text & seen) | new
