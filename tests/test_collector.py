"""Collector logic with a fake HTTP layer: no network, invented data only."""

from __future__ import annotations

import csv
import gzip
import json
from datetime import UTC, date, datetime, timedelta, timezone

import pytest

from skill_detector.collector import ba, run
from skill_detector.collector import config as C
from skill_detector.collector.store import Day, GzJsonl, TextIndex, append_run, last_ok_items

DAY = date(2026, 12, 18)
no_sleep = lambda s: None  # noqa: E731
BERLIN = timezone(timedelta(hours=1))


def read_gz(path):
    with gzip.open(path, "rt", encoding="utf-8") as fh:
        return [json.loads(line) for line in fh]


# --- splitting -----------------------------------------------------------------------------------
def test_plan_keeps_small_search_whole():
    assert ba.plan(lambda p: 500, {"berufsfeld": "x"}) == [({"berufsfeld": "x"}, 500)]


def test_plan_splits_until_every_part_fits(monkeypatch):
    monkeypatch.setattr(C, "SEARCH_LIMIT", 100)

    def count(p):  # 250 ads: direct employers 180 -> still too big -> split by contract type
        if "befristung" in p:
            return 60
        if "pav" in p:
            return 180 if (p["pav"], p["zeitarbeit"]) == ("false", "false") else 23
        return 250

    leaves = ba.plan(count, {"berufsfeld": "x"})
    assert all(n <= 100 for _, n in leaves)
    assert len(leaves) == 3 + 3  # 3 small pav/zeitarbeit parts + 3 contract-type parts


def test_plan_returns_oversized_leaf_when_no_split_is_left(monkeypatch):
    monkeypatch.setattr(C, "SEARCH_LIMIT", 10)
    leaves = ba.plan(lambda p: 50, {"berufsfeld": "x"})
    assert any(n > 10 for _, n in leaves)  # caller flags it as a problem


# --- store ---------------------------------------------------------------------------------------
def test_writer_leaves_no_file_when_it_fails(tmp_path):
    path = tmp_path / "a" / "list.jsonl.gz"
    with pytest.raises(RuntimeError), GzJsonl(path) as w:
        w.write({"a": 1})
        raise RuntimeError("broken run")
    assert not path.exists() and not path.with_name("list.jsonl.gz.tmp").exists()


def test_text_index_round_trip(tmp_path):
    idx = TextIndex(tmp_path, "ba")
    assert idx.load() == set()
    idx.save({"b", "a"})
    assert idx.load() == {"a", "b"}


def test_runs_csv_header_once_and_last_ok(tmp_path):
    append_run(tmp_path, {"source": "ba", "status": "ok", "items": 10})
    append_run(tmp_path, {"source": "ba", "status": "error", "items": 0})
    rows = list(csv.DictReader((tmp_path / "runs.csv").open(encoding="utf-8")))
    assert len(rows) == 2
    assert last_ok_items(tmp_path, "ba") == 10


# --- BA source with a fake API --------------------------------------------------------------------
def fake_ba(ads_per_field: int, fail_detail_for=()):
    calls = {"detail": 0}

    def get(url, params=None, headers=None, as_text=False):
        if "/v4/jobdetails/" in url:
            calls["detail"] += 1
            import base64

            ref = base64.b64decode(url.rsplit("/", 1)[1]).decode()
            if ref in fail_detail_for:
                from skill_detector.collector.http import HttpError

                raise HttpError(404, url)
            return {"stellenangebotsBeschreibung": f"text {ref}"}
        field = params["berufsfeld"]
        refs = [f"{field[:3]}-{i}" for i in range(ads_per_field)]
        if params["size"] == 1:
            return {"maxErgebnisse": len(refs)}
        start = (params["page"] - 1) * params["size"]
        page = refs[start : start + params["size"]]
        return {
            "maxErgebnisse": len(refs),
            "ergebnisliste": [
                {
                    "referenznummer": r,
                    "datumErsteVeroeffentlichung": f"2026-12-{10 + int(r.split('-')[1]) % 9:02d}",
                }
                for r in page
            ],
        }

    return get, calls


def test_ba_lists_everything_and_fetches_text_only_once(tmp_path, monkeypatch):
    monkeypatch.setattr(C, "OFFICE_FIELDS", ["Informatik", "Verwaltung"])
    get, calls = fake_ba(ads_per_field=7)
    day = Day(tmp_path, DAY)
    stats, index = ba.collect(get, day, have_text=set(), detail_cap=100, sleep=no_sleep)
    assert stats["status"] == "ok" and stats["items"] == 14 and stats["new_texts"] == 14
    assert len(read_gz(day.dir / "ba" / "list.jsonl.gz")) == 14
    # second day: the same ads are listed again, but no text is fetched twice
    calls["detail"] = 0
    stats2, index2 = ba.collect(get, Day(tmp_path, date(2026, 12, 19)), index, 100, no_sleep)
    assert calls["detail"] == 0 and stats2["new_texts"] == 0 and index2 == index


def test_ba_detail_cap_takes_newest_first_and_keeps_backlog(tmp_path, monkeypatch):
    monkeypatch.setattr(C, "OFFICE_FIELDS", ["Informatik"])
    get, _ = fake_ba(ads_per_field=10)
    stats, index = ba.collect(get, Day(tmp_path, DAY), set(), detail_cap=3, sleep=no_sleep)
    assert stats["new_texts"] == 3 and stats["pending_texts"] == 7
    details = read_gz(Day(tmp_path, DAY).dir / "ba" / "details.jsonl.gz")
    assert {d["referenznummer"] for d in details} == {"Inf-8", "Inf-7", "Inf-6"}  # newest dates


def test_ba_index_drops_ads_no_longer_listed(tmp_path, monkeypatch):
    monkeypatch.setattr(C, "OFFICE_FIELDS", ["Informatik"])
    get, _ = fake_ba(ads_per_field=2)
    _, index = ba.collect(get, Day(tmp_path, DAY), {"gone-1", "Inf-0"}, 10, no_sleep)
    assert index == {"Inf-0", "Inf-1"}  # bounded by live ads: the state file cannot only grow


def test_ba_taken_down_ad_is_counted_not_fatal(tmp_path, monkeypatch):
    monkeypatch.setattr(C, "OFFICE_FIELDS", ["Informatik"])
    get, _ = fake_ba(ads_per_field=40, fail_detail_for={"Inf-3"})
    stats, index = ba.collect(get, Day(tmp_path, DAY), set(), 100, no_sleep)
    assert stats["errors"] == 1 and "Inf-3" not in index and stats["status"] == "ok"


def test_ba_short_list_is_flagged(tmp_path, monkeypatch):
    monkeypatch.setattr(C, "OFFICE_FIELDS", ["Informatik"])
    get, _ = fake_ba(ads_per_field=5)

    def lying_get(url, params=None, headers=None, as_text=False):
        d = get(url, params, headers)
        if params and params.get("size") == 1:
            d["maxErgebnisse"] = 50  # API says 50, but only 5 arrive
        return d

    stats, _ = ba.collect(lying_get, Day(tmp_path, DAY), set(), 10, no_sleep)
    assert stats["status"] == "warn" and "received 5 of 50" in stats["note"]


# --- whole run ------------------------------------------------------------------------------------
def fake_sources(monkeypatch, results):
    def make(name):
        def collect(get, day, have, sleep):
            status = results[name]
            if status == "raise":
                raise RuntimeError("source down")
            with day.writer(name, "list") as w:
                w.write({"id": 1})
            return {"status": status, "items": 1, "new_texts": 1, "note": ""}, have | {f"{name}1"}

        return collect

    monkeypatch.setattr(run, "SOURCES", {n: make(n) for n in results})


def test_run_completes_day_and_saves_indexes(tmp_path, monkeypatch):
    fake_sources(monkeypatch, {"ba": "ok", "arbeitnow": "ok"})
    assert run.run(tmp_path, DAY, get=object(), sleep=no_sleep) == 0
    d = Day(tmp_path, DAY)
    assert d.is_complete()
    assert TextIndex(tmp_path, "ba").load() == {"ba1"}
    manifest = json.loads((d.dir / "manifest.json").read_text(encoding="utf-8"))
    assert set(manifest["sources"]) == {"ba", "arbeitnow"}


def test_run_failing_source_gives_exit_1_and_keeps_its_old_index(tmp_path, monkeypatch):
    TextIndex(tmp_path, "arbeitnow").save({"old"})
    fake_sources(monkeypatch, {"ba": "ok", "arbeitnow": "raise"})
    assert run.run(tmp_path, DAY, get=object(), sleep=no_sleep) == 1
    assert TextIndex(tmp_path, "arbeitnow").load() == {"old"}
    rows = list(csv.DictReader((tmp_path / "runs.csv").open(encoding="utf-8")))
    assert [r["status"] for r in rows] == ["ok", "error"]


def test_run_skips_complete_day_and_redoes_broken_one(tmp_path, monkeypatch):
    fake_sources(monkeypatch, {"ba": "ok"})
    broken = Day(tmp_path, DAY).dir / "ba" / "list.jsonl.gz.tmp"
    broken.parent.mkdir(parents=True)
    broken.write_bytes(b"half")  # left over from a crashed run
    assert run.run(tmp_path, DAY, get=object(), sleep=no_sleep) == 0
    assert not broken.exists()
    assert run.run(tmp_path, DAY, get=object(), sleep=no_sleep) == 0  # already complete
    assert len(list(csv.DictReader((tmp_path / "runs.csv").open(encoding="utf-8")))) == 1


def test_partial_run_never_marks_day_complete(tmp_path, monkeypatch):
    fake_sources(monkeypatch, {"ba": "ok", "arbeitnow": "ok"})
    run.run(tmp_path, DAY, only=["ba"], get=object(), sleep=no_sleep)
    assert not Day(tmp_path, DAY).is_complete()


def test_sudden_drop_is_a_warning(tmp_path, monkeypatch):
    append_run(tmp_path, {"source": "ba", "status": "ok", "items": 100})
    fake_sources(monkeypatch, {"ba": "ok"})  # fake source returns 1 item
    run.run(tmp_path, DAY, get=object(), sleep=no_sleep)
    rows = list(csv.DictReader((tmp_path / "runs.csv").open(encoding="utf-8")))
    assert rows[-1]["status"] == "warn" and "half" in rows[-1]["note"]


def test_partial_run_does_not_save_text_index(tmp_path, monkeypatch):
    # the next real run deletes the partial day folder, so its texts would be lost for good
    fake_sources(monkeypatch, {"ba": "ok"})
    run.run(tmp_path, DAY, only=["ba"], get=object(), sleep=no_sleep)
    assert TextIndex(tmp_path, "ba").load() == set()


# --- slower runs (pre-mortem L3) and UTC days (L4) ------------------------------------------------
def at(monkeypatch, *times):
    """Let the collector's clock show these UTC times one after the other (last one repeats)."""
    left = [datetime.fromisoformat(t).replace(tzinfo=UTC) for t in times]

    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            t = left.pop(0) if len(left) > 1 else left[0]
            return t.astimezone(tz) if tz else t.astimezone(BERLIN).replace(tzinfo=None)

    monkeypatch.setattr(run, "datetime", Clock)


def past_runs(root, minutes, n=5):
    for i in range(n):
        append_run(
            root,
            {
                "source": "ba",
                "status": "ok",
                "items": 1,
                "started_utc": f"2026-12-1{i}T05:00:00Z",
                "finished_utc": f"2026-12-1{i}T05:{minutes:02d}:00Z",
            },
        )


@pytest.mark.parametrize(
    "usual, took, runs_before, status",
    [
        (10, 25, 5, "warn"),  # 2.5 times the usual minutes
        (10, 18, 5, "ok"),  # slower, but not double
        (1, 2.5, 5, "ok"),  # more than double, but only 1.5 minutes longer
        (10, 25, 2, "ok"),  # too few runs to know what is usual
    ],
)
def test_slow_run_is_a_warning(tmp_path, monkeypatch, usual, took, runs_before, status):
    past_runs(tmp_path, usual, runs_before)
    fake_sources(monkeypatch, {"ba": "ok"})
    end = datetime(2026, 12, 18, 5, 0) + timedelta(minutes=took)  # noqa: DTZ001
    at(monkeypatch, "2026-12-18T05:00:00", "2026-12-18T05:00:00", end.isoformat())
    run.run(tmp_path, DAY, get=object(), sleep=no_sleep)
    rows = list(csv.DictReader((tmp_path / "runs.csv").open(encoding="utf-8")))
    assert rows[-1]["status"] == status
    assert ("slow" in rows[-1]["note"]) == (status == "warn")


def test_day_folder_is_the_utc_day_not_the_berlin_day(monkeypatch):
    at(monkeypatch, "2026-12-18T23:30:00")  # 00:30 on the 19th in Berlin
    assert run.today_utc() == date(2026, 12, 18)
    assert run._now() == "2026-12-18T23:30:00Z"
