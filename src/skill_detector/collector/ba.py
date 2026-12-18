"""BA Jobsuche: full daily list of office-job ads + ad texts for ads we have no text for yet."""

from __future__ import annotations

import base64
import time
from collections.abc import Callable

from .. import COLLECTOR_VERSION
from . import config as C
from .http import Get, HttpError
from .store import Day

SOURCE = "ba"


def plan(count: Callable[[dict], int], base: dict, level: int = 0) -> list[tuple[dict, int]]:
    """Split a search until every part is under SEARCH_LIMIT. Returns (params, expected) leaves.
    A leaf still over the limit after the last split level is returned as is (flagged later)."""
    n = count(base)
    if n <= C.SEARCH_LIMIT or level >= len(C.BA_SPLITS):
        return [(base, n)]
    leaves: list[tuple[dict, int]] = []
    for extra in C.BA_SPLITS[level]:
        leaves += plan(count, {**base, **extra}, level + 1)
    return leaves


def collect(
    get: Get,
    day: Day,
    have_text: set[str],
    detail_cap: int = C.BA_DETAIL_CAP,
    sleep: Callable[[float], None] = time.sleep,
) -> tuple[dict, set[str]]:
    """Returns (stats, new text index)."""

    def search(params: dict) -> dict:
        return get(f"{C.BA_URL}/v6/jobs", params=params, headers=C.BA_HEADERS)

    def count(params: dict) -> int:
        return int(search({**params, "size": 1, "page": 1}).get("maxErgebnisse") or 0)

    seen: set[str] = set()
    pending: list[tuple[str, str]] = []  # (first published, ad number) without saved text
    leaves_info, problems = [], []
    expected_total = 0

    with day.writer(SOURCE, "list") as out:
        for field in C.OFFICE_FIELDS:
            base = {"angebotsart": 1, "berufsfeld": field}
            for params, expected in plan(count, base):
                expected_total += expected
                leaf_ids: set[str] = set()
                page = 1
                while True:
                    batch = search({**params, "size": C.BA_PAGE_SIZE, "page": page})
                    items = batch.get("ergebnisliste") or []
                    for it in items:
                        ref = it.get("referenznummer")
                        if not ref:
                            continue
                        leaf_ids.add(ref)
                        if ref in seen:  # same ad under two job fields: keep the first
                            continue
                        seen.add(ref)
                        out.write({"_field": field, "_cv": COLLECTOR_VERSION, **it})
                        if ref not in have_text:
                            pending.append((it.get("datumErsteVeroeffentlichung") or "", ref))
                    if len(items) < C.BA_PAGE_SIZE or page * C.BA_PAGE_SIZE >= C.SEARCH_LIMIT:
                        break
                    page += 1
                    sleep(C.BA_LIST_PAUSE_S)
                split = {k: v for k, v in params.items() if k not in base}
                leaves_info.append(
                    {
                        "field": field,
                        "split": split,
                        "expected": expected,
                        "received": len(leaf_ids),
                    }
                )
                if expected > C.SEARCH_LIMIT:
                    problems.append(f"{field} {split}: {expected} > search limit")
                # the list can change while we page; allow 0.5 % drift
                elif len(leaf_ids) < expected * 0.995:
                    problems.append(f"{field} {split}: received {len(leaf_ids)} of {expected}")

    pending.sort(reverse=True)  # newest first; the backlog is worked off over the next days
    todo = pending[:detail_cap]
    fetched: set[str] = set()
    errors = 0
    with day.writer(SOURCE, "details") as out:
        for _, ref in todo:
            key = base64.b64encode(ref.encode()).decode()
            try:
                d = get(f"{C.BA_URL}/v4/jobdetails/{key}", headers=C.BA_HEADERS)
            except HttpError as e:
                if e.status >= 500 or e.status == 429:
                    raise  # server trouble after retries: stop, the day is not trustworthy
                errors += 1  # 404 etc.: ad was taken down between list and detail call
                continue
            out.write({"referenznummer": ref, "_cv": COLLECTOR_VERSION, **d})
            fetched.add(ref)
            sleep(C.BA_DETAIL_PAUSE_S)

    if todo and errors > 0.05 * len(todo):
        problems.append(f"{errors} of {len(todo)} detail calls failed")
    stats = {
        "status": "warn" if problems else "ok",
        "items": len(seen),
        "expected": expected_total,
        "new_texts": len(fetched),
        "pending_texts": len(pending) - len(fetched),
        "errors": errors,
        "note": "; ".join(problems)[:500],
        "leaves": leaves_info,
    }
    return stats, (have_text & seen) | fetched
