"""M3 gold tables: counting rules on invented ads."""

from __future__ import annotations

from datetime import date, timedelta

import polars as pl

from skill_detector.collector.store import Day
from skill_detector.process import run as proc
from skill_detector.skills import scan

FRI = date(2026, 12, 18)  # first collection day; its week starts Monday 2026-12-14
MON = date(2026, 12, 21)


def ba(ref, title, city="Hamburg", company="Muster GmbH", plz="20095", region=None):
    return {
        "referenznummer": ref,
        "stellenangebotsTitel": title,
        "firma": company,
        "_field": "Informatik",
        "_cv": 1,
        "stellenlokationen": [{"adresse": {"ort": city, "plz": plz, "region": region}}],
    }


def write_day(root, day, ads, texts=None, arbeitnow=()):
    d = Day(root, day)
    with d.writer("ba", "list") as w:
        for a in ads:
            w.write(a)
    with d.writer("ba", "details") as w:
        for ref, text in (texts or {}).items():
            w.write({"referenznummer": ref, "stellenangebotsBeschreibung": text, "_cv": 1})
    for name in ("list", "details"):
        with d.writer("arbeitnow", name) as w:
            for slug, city in arbeitnow:
                w.write(
                    {
                        "slug": slug,
                        "title": f"Dev {slug}",
                        "company_name": "Other AG",
                        "location": city,
                        "description": "Python",
                    }
                )
    ok = {"status": "ok"}
    d.finish({"sources": {"ba": ok, "arbeitnow": ok}}, complete=True)


OLD = [ba(f"old{i}", f"Old job {i}", c) for i, c in enumerate(["Hamburg", "Berlin", "München"] * 3)]


def row(df, **want):
    for k, v in want.items():
        df = df.filter(pl.col(k) == v)
    assert df.height <= 1
    return df.row(0, named=True) if df.height else None


def week(root, monday):
    return pl.read_parquet(root / "gold" / "skill_week" / f"week={monday}.parquet")


def test_week_table_counts_new_jobs_once_per_area(tmp_path):
    write_day(tmp_path, FRI, OLD, {"old0": "Python"})
    new = [
        ba("n1", "Analyst (m/w/d)", "Hamburg"),
        ba("n2", "Analyst (w/m/d)", "Hamburg"),  # the same job posted twice in Hamburg ...
        ba("n3", "Analyst", "Berlin"),  # ... and once in Berlin
        ba("n4", "Controller", "Hamburg"),
        ba("n5", "No text yet", "Hamburg"),
    ]
    sql = "SQL und Excel"
    write_day(tmp_path, MON, OLD + new, {"n1": sql, "n2": sql, "n3": sql, "n4": "Excel"})
    assert proc.run(tmp_path) == 0
    w = week(tmp_path, MON)
    germany = row(w, area_level="country", skill="SQL", source="ba")
    assert germany["area"] == "Germany"
    assert (germany["jobs_with_skill"], germany["jobs_with_text"], germany["jobs_total"]) == (
        1,
        2,
        3,
    )
    assert germany["share_pct"] == 50.0
    assert row(w, area="Hamburg", skill="SQL")["jobs_with_skill"] == 1
    assert row(w, area="Berlin", skill="SQL")["share_pct"] == 100.0
    assert row(w, area="Hamburg", skill="Excel")["jobs_with_skill"] == 2
    assert w.filter(pl.col("skill") == "Python").is_empty()  # old0 is not a new job
    assert set(w["days_covered"]) == {1}
    # the first week holds only the first collection day = no new jobs known -> no table
    assert not (tmp_path / "gold" / "skill_week" / f"week={date(2026, 12, 14)}.parquet").exists()


def test_open_table_and_foreign_places(tmp_path):
    abroad = [
        ("x1", "Munich, Germany"),
        ("x2", "London"),
        ("x3", "Paris, France"),
        ("x4", "Berlin"),
    ]
    abroad += [("x5", "Remote"), ("x6", "Berlin, Connecticut, USA"), ("x7", "Germany")]
    write_day(tmp_path, FRI, OLD, {"old0": "Python"}, arbeitnow=abroad)
    proc.run(tmp_path)
    t = pl.read_parquet(tmp_path / "gold" / "skill_open.parquet")
    a = t.filter(pl.col("source") == "arbeitnow")
    assert row(a, area_level="country")["jobs_total"] == 3  # x1, x4, x7
    assert set(a.filter(pl.col("area_level") == "city")["area"]) == {"München", "Berlin"}
    b = row(t, source="ba", area_level="country", skill="Python")
    assert (b["jobs_with_skill"], b["jobs_with_text"], b["jobs_total"]) == (1, 1, 9)


def test_closed_ads_stay_in_their_week(tmp_path):
    write_day(tmp_path, FRI, OLD)
    write_day(tmp_path, MON, [*OLD, ba("n1", "Analyst")], {"n1": "SQL"})
    for i in (1, 2):
        write_day(tmp_path, MON + timedelta(i), OLD)  # n1 is gone again
    proc.run(tmp_path)
    assert row(week(tmp_path, MON), area_level="country", skill="SQL")["jobs_total"] == 1


def test_new_word_list_version_searches_all_texts_again(tmp_path, monkeypatch):
    write_day(tmp_path, FRI, OLD, {"old0": "Python"})
    proc.run(tmp_path)
    assert scan.scan_new_texts(tmp_path) == 0  # nothing new
    monkeypatch.setattr(scan, "WORDLIST_VERSION", 99)
    assert scan.scan_new_texts(tmp_path) == 1
    assert [d.name for d in (tmp_path / "silver" / "skills").iterdir()] == ["v99"]


def test_rebuilding_gives_the_same_rows_in_the_same_order(tmp_path):
    everything = {f"old{i}": "Python SQL Java Linux Git Docker SAP Excel" for i in range(9)}
    write_day(tmp_path, FRI, OLD, everything)
    proc.run(tmp_path)
    path = tmp_path / "gold" / "skill_open.parquet"
    first = pl.read_parquet(path)
    for _ in range(3):
        proc.run(tmp_path)
        assert pl.read_parquet(path).equals(first)


def test_ba_ads_abroad_are_not_german_demand(tmp_path):
    ads = [
        ba("de1", "Job 1", "Ulm", region="BAYERN", plz=None),  # state is enough
        ba("de2", "Job 2", None, region=None, plz=None),  # no place at all: stays in
        ba("at1", "Job 3", "Linz", region="OBEROESTERREICH", plz="4020"),
        ba("at2", "Job 4", "Wien", region="WIEN", plz=None),
        ba("ch1", "Job 5", "Zürich", region=None, plz="8032"),
        ba("at3", "Job 6", "Wien", region=None, plz=None),  # only a city name
        ba("de3", "Job 7", "Berlin", region=None, plz=None),
    ]
    write_day(tmp_path, FRI, OLD + ads, {a["referenznummer"]: "SQL" for a in ads})
    proc.run(tmp_path)
    t = pl.read_parquet(tmp_path / "gold" / "skill_open.parquet")
    assert row(t, area_level="country", skill="SQL")["jobs_with_skill"] == 3
    assert set(t.filter(pl.col("area_level") == "city")["area"]) == {"Ulm", "Berlin"}
