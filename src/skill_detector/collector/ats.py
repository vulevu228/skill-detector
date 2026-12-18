"""Company career pages (Greenhouse, Lever, Ashby, Personio, SmartRecruiters).

list.jsonl.gz    one small row per posting, every day
details.jsonl.gz the full raw posting (with text), only for postings not seen before
"""

from __future__ import annotations

import time
import xml.etree.ElementTree as ET
from collections.abc import Callable

from .. import COLLECTOR_VERSION
from . import config as C
from .http import Get
from .store import Day

SOURCE = "ats"


def _personio(xml_text: str) -> list[dict]:
    out = []
    for p in ET.fromstring(xml_text).iter("position"):
        row: dict = {}
        for child in p:
            if child.tag == "jobDescriptions":
                row["jobDescriptions"] = [
                    {"name": d.findtext("name"), "value": d.findtext("value")}
                    for d in child.iter("jobDescription")
                ]
            elif len(child) == 0:
                row[child.tag] = child.text
        out.append(row)
    return out


def fetch_company(get: Get, ats: str, slug: str) -> list[tuple[str, dict, dict]]:
    """Returns (posting id, small list row, full posting or {} if text needs another call)."""
    rows = []
    if ats == "greenhouse":
        data = get(
            f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs", params={"content": "true"}
        )
        for j in data.get("jobs", []):
            small = {
                "title": j.get("title"),
                "location": (j.get("location") or {}).get("name"),
                "updated_at": j.get("updated_at"),
                "url": j.get("absolute_url"),
            }
            rows.append((str(j["id"]), small, j))
    elif ats == "lever":
        for j in get(f"https://api.lever.co/v0/postings/{slug}", params={"mode": "json"}):
            cat = j.get("categories") or {}
            small = {
                "title": j.get("text"),
                "location": cat.get("location"),
                "created_at": j.get("createdAt"),
                "url": j.get("hostedUrl"),
            }
            rows.append((str(j["id"]), small, j))
    elif ats == "ashby":
        data = get(
            f"https://api.ashbyhq.com/posting-api/job-board/{slug}",
            params={"includeCompensation": "true"},
        )
        for j in data.get("jobs", []):
            small = {
                "title": j.get("title"),
                "location": j.get("location"),
                "published_at": j.get("publishedAt"),
                "url": j.get("jobUrl"),
            }
            rows.append((str(j["id"]), small, j))
    elif ats == "personio":
        for j in _personio(get(f"https://{slug}.jobs.personio.de/xml", as_text=True)):
            small = {
                "title": j.get("name"),
                "location": j.get("office"),
                "created_at": j.get("createdAt"),
                "url": f"https://{slug}.jobs.personio.de/job/{j.get('id')}",
            }
            rows.append((str(j.get("id")), small, j))
    elif ats == "smartrecruiters":
        offset = 0
        while True:
            data = get(
                f"https://api.smartrecruiters.com/v1/companies/{slug}/postings",
                params={"limit": 100, "offset": offset},
            )
            content = data.get("content") or []
            for j in content:
                loc = j.get("location") or {}
                small = {
                    "title": j.get("name"),
                    "location": loc.get("city"),
                    "country": loc.get("country"),
                    "released": j.get("releasedDate"),
                }
                rows.append((str(j["id"]), small, {}))  # text needs one call per posting
            offset += len(content)
            if not content or offset >= int(data.get("totalFound") or 0):
                break
    else:
        raise ValueError(f"unknown ATS {ats}")
    return rows


def collect(
    get: Get, day: Day, have_text: set[str], sleep: Callable[[float], None] = time.sleep
) -> tuple[dict, set[str]]:
    seen: set[str] = set()
    new: set[str] = set()
    failed = []
    with day.writer(SOURCE, "list") as lst, day.writer(SOURCE, "details") as det:
        for ats, slug, name in C.COMPANIES:
            try:
                rows = fetch_company(get, ats, slug)
            except Exception as e:  # one broken career page must not stop the others
                failed.append(f"{name}: {type(e).__name__}")
                continue
            for pid, small, full in rows:
                key = f"{ats}:{slug}:{pid}"
                if key in seen:
                    continue
                seen.add(key)
                lst.write({"_id": key, "_company": name, "_cv": COLLECTOR_VERSION, **small})
                if key in have_text:
                    continue
                if not full and ats == "smartrecruiters":
                    try:
                        full = get(
                            f"https://api.smartrecruiters.com/v1/companies/{slug}/postings/{pid}"
                        )
                    except Exception:
                        continue  # try again tomorrow
                    sleep(C.ATS_PAUSE_S)
                det.write({"_id": key, "_company": name, "_cv": COLLECTOR_VERSION, **full})
                new.add(key)
            sleep(C.ATS_PAUSE_S)
    if len(failed) == len(C.COMPANIES):
        status = "error"
    else:
        status = "warn" if failed else "ok"
    stats = {
        "status": status,
        "items": len(seen),
        "expected": "",
        "new_texts": len(new),
        "pending_texts": 0,
        "errors": len(failed),
        "note": "; ".join(failed)[:500],
    }
    return stats, (have_text & seen) | new
