"""Adzuna summary calls only: ads per category in Germany (+ mean salary), as a cross-check.

Needs ADZUNA_APP_ID and ADZUNA_APP_KEY in the environment; without them the source is
"skipped". Not tested against the real API yet (keys exist only as HamburgStudentJobs secrets).
"""

from __future__ import annotations

import os
import time
from collections.abc import Callable

from .. import COLLECTOR_VERSION
from . import config as C
from .http import Get
from .store import Day

SOURCE = "adzuna"


def collect(
    get: Get, day: Day, have_text: set[str], sleep: Callable[[float], None] = time.sleep
) -> tuple[dict, set[str]]:
    app_id, app_key = os.environ.get("ADZUNA_APP_ID"), os.environ.get("ADZUNA_APP_KEY")
    if not (app_id and app_key):
        return {
            "status": "skipped",
            "items": 0,
            "expected": "",
            "new_texts": 0,
            "pending_texts": 0,
            "errors": 0,
            "note": "no ADZUNA_APP_ID/KEY",
        }, have_text
    auth = {"app_id": app_id.strip(), "app_key": app_key.strip()}
    cats = get(f"{C.ADZUNA_URL}/categories", params=auth).get("results", [])
    calls, rows = 1, 0
    with day.writer(SOURCE, "categories") as out:
        for cat in cats[: C.ADZUNA_MAX_CALLS - 1]:
            tag = cat.get("tag")
            d = get(
                f"{C.ADZUNA_URL}/search/1", params={**auth, "category": tag, "results_per_page": 1}
            )
            calls += 1
            out.write(
                {
                    "_cv": COLLECTOR_VERSION,
                    "category": tag,
                    "label": cat.get("label"),
                    "count": d.get("count"),
                    "mean_salary_eur": d.get("mean"),
                }
            )
            rows += 1
            sleep(2.5)  # free plan: 25 calls/minute
    return {
        "status": "ok",
        "items": rows,
        "expected": len(cats),
        "new_texts": 0,
        "pending_texts": 0,
        "errors": 0,
        "note": f"{calls} calls",
    }, have_text
