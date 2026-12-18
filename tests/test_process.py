"""M2 bronze + silver on invented landing days (written exactly like the collector does)."""

from __future__ import annotations

from datetime import date, timedelta

import polars as pl
import pytest

from skill_detector.collector.store import Day
from skill_detector.process import run as proc
from skill_detector.silver.build import clean_text, load_state, update_day

D1 = date(2026, 12, 18)


def make_day(root, day, ba=(), arbeitnow=(), texts=(), status=None, complete=True):
    """ba / arbeitnow: ad ids listed that day; texts: BA ids whose text was saved that day."""
    d = Day(root, day)
    with d.writer("ba", "list") as w:
        for ref in ba:
            w.write(
                {
                    "referenznummer": ref,
                    "stellenangebotsTitel": f"Data Analyst {ref}",
                    "firma": "Muster GmbH",
                    "_field": "Informatik",
                    "_cv": 1,
                    "datumErsteVeroeffentlichung": "2026-12-10",
                    "stellenlokationen": [
                        {
                            "adresse": {"ort": "Hamburg", "plz": "20095"},
                            "breite": 53.5,
                            "laenge": 10.0,
                        }
                    ],
                }
            )
    with d.writer("ba", "details") as w:
        for ref in texts:
            w.write(
                {
                    "referenznummer": ref,
                    "stellenangebotsBeschreibung": "**SQL** und Python",
                    "hauptberufId": 123,
                    "_cv": 1,
                }
            )
    with d.writer("arbeitnow", "list") as w:
        for slug in arbeitnow:
            w.write(
                {
                    "slug": slug,
                    "title": "Analyst",
                    "company_name": "Other AG",
                    "created_at": 1765000000,
                    "remote": True,
                    "tags": ["sql"],
                    "_cv": 1,
                }
            )
    status = status or {"ba": "ok", "arbeitnow": "ok"}
    d.finish({"sources": {k: {"status": v} for k, v in status.items()}}, complete=complete)


def open_ads(root) -> pl.DataFrame:
    return pl.read_parquet(root / "silver" / load_state(root)["open_file"])


def closed_ads(root) -> pl.DataFrame:
    files = list((root / "silver" / "ads_closed").rglob("*.parquet"))
    return pl.concat([pl.read_parquet(f) for f in files]) if files else pl.DataFrame()


def test_first_day_builds_bronze_and_silver(tmp_path):
    make_day(tmp_path, D1, ba=["a", "b"], arbeitnow=["x"], texts=["a"])
    assert proc.run(tmp_path) == 0
    ads = open_ads(tmp_path)
    assert ads.height == 3
    assert set(ads["first_seen"].to_list()) == {D1}
    a = ads.filter(pl.col("ad_id") == "a").row(0, named=True)
    assert a["city"] == "Hamburg" and a["posted"] == date(2026, 12, 10) and a["lat"] == 53.5
    texts = pl.read_parquet(tmp_path / "silver" / "texts" / f"date={D1}" / "part.parquet")
    assert texts["text"].to_list() == ["SQL und Python"]  # markdown removed


def test_ad_closes_only_after_two_missing_complete_days(tmp_path):
    make_day(tmp_path, D1, ba=["a", "b"])
    make_day(tmp_path, D1 + timedelta(1), ba=["a"])  # b missing once
    proc.run(tmp_path)
    assert set(open_ads(tmp_path)["ad_id"]) == {"a", "b"}
    make_day(tmp_path, D1 + timedelta(2), ba=["a"])  # b missing twice -> closed
    proc.run(tmp_path)
    assert set(open_ads(tmp_path)["ad_id"]) == {"a"}
    b = closed_ads(tmp_path).row(0, named=True)
    assert b["ad_id"] == "b" and b["last_seen"] == D1
    assert load_state(tmp_path)["closed_total"] == 1


def test_ad_coming_back_resets_the_miss_count(tmp_path):
    make_day(tmp_path, D1, ba=["a", "b"])
    make_day(tmp_path, D1 + timedelta(1), ba=["a"])
    make_day(tmp_path, D1 + timedelta(2), ba=["a", "b"])
    make_day(tmp_path, D1 + timedelta(3), ba=["a"])
    proc.run(tmp_path)
    b = open_ads(tmp_path).filter(pl.col("ad_id") == "b").row(0, named=True)
    assert b["missed"] == 1 and b["days_seen"] == 2 and b["last_seen"] == D1 + timedelta(2)


def test_failed_source_does_not_close_its_ads(tmp_path):
    make_day(tmp_path, D1, ba=["a"], arbeitnow=["x"])
    for i in (1, 2, 3):  # Arbeitnow down three days: its ads must stay open
        make_day(tmp_path, D1 + timedelta(i), ba=["a"], status={"ba": "ok", "arbeitnow": "error"})
    proc.run(tmp_path)
    x = open_ads(tmp_path).filter(pl.col("ad_id") == "x").row(0, named=True)
    assert x["missed"] == 0


def test_incomplete_day_is_skipped_and_not_counted_as_missing(tmp_path):
    make_day(tmp_path, D1, ba=["a", "b"])
    make_day(tmp_path, D1 + timedelta(1), ba=[], complete=False)  # collector broke off
    make_day(tmp_path, D1 + timedelta(2), ba=["a"])
    proc.run(tmp_path)
    b = open_ads(tmp_path).filter(pl.col("ad_id") == "b").row(0, named=True)
    assert b["missed"] == 1  # only the complete day counted


def test_rerun_does_nothing_and_day_cannot_be_applied_twice(tmp_path):
    make_day(tmp_path, D1, ba=["a"])
    proc.run(tmp_path)
    proc.run(tmp_path)
    assert open_ads(tmp_path)["days_seen"].to_list() == [1]
    with pytest.raises(ValueError):
        update_day(tmp_path, D1, {"ba"})


def test_crash_before_state_redoes_day_cleanly(tmp_path, monkeypatch):
    make_day(tmp_path, D1, ba=["a"])
    proc.run(tmp_path)
    make_day(tmp_path, D1 + timedelta(1), ba=["a"])
    import skill_detector.silver.build as sb

    monkeypatch.setattr(sb, "_save_state", lambda *a: (_ for _ in ()).throw(OSError("power")))
    with pytest.raises(OSError):
        proc.run(tmp_path)
    monkeypatch.undo()
    proc.run(tmp_path)  # redo from yesterday's open file
    assert open_ads(tmp_path)["days_seen"].to_list() == [2]


def test_duplicates_get_one_primary(tmp_path):
    make_day(tmp_path, D1, ba=["a", "b"])  # same company + title pattern differs by id...
    proc.run(tmp_path)
    ads = open_ads(tmp_path)
    assert ads["dup_rank"].min() == 1
    # titles differ ("Data Analyst a" vs "... b"), so they are not duplicates
    assert ads["dup_count"].to_list() == [1, 1]


def test_rebuild_replays_everything(tmp_path):
    make_day(tmp_path, D1, ba=["a"])
    make_day(tmp_path, D1 + timedelta(1), ba=["a"])
    proc.run(tmp_path)
    proc.run(tmp_path, rebuild=True)
    assert open_ads(tmp_path)["days_seen"].to_list() == [2]


@pytest.mark.parametrize(
    "raw, want",
    [
        ("&lt;p&gt;Python &amp;amp; SQL&lt;/p&gt;", "Python & SQL"),  # Greenhouse double escape
        ("<ul><li>Excel</li><li>Power BI</li></ul>", "Excel\nPower BI"),
        ("## Aufgaben\n**SQL**", "Aufgaben\nSQL"),
        ("", None),
    ],
)
def test_clean_text(raw, want):
    assert clean_text(raw) == want
