"""M4 labelling sheet: fair sample, and marks typed in Excel come back correctly."""

from __future__ import annotations

from collections import Counter
from datetime import timedelta

import pytest
from openpyxl import load_workbook
from test_gold import FRI, MON, OLD, ba, write_day

from skill_detector import labels
from skill_detector.process import run as proc
from skill_detector.skills.wordlist import SKILLS


def ads(n):
    return [
        {
            "nr": i,
            "title": f"Job {i}",
            "company": "Muster GmbH",
            "city": "Berlin",
            "text": "=1+1\nSQL",
        }
        for i in range(1, n + 1)
    ]


def test_every_skill_has_its_own_cell():
    cells = labels.skill_cells()
    assert set(cells) == {s.name for s in SKILLS if s.since == 1}
    assert len(set(cells.values())) == len(cells)


def test_marks_come_back_and_unfinished_ads_are_left_out(tmp_path):
    path = tmp_path / "labels.xlsx"
    labels.write_sheet(ads(3), path)
    wb = load_workbook(path)
    assert wb["Ad 1"]["A5"].value == "=1+1" and wb["Ad 1"]["A5"].data_type == "s"
    cells = labels.skill_cells()
    for tab in ("Ad 1", "Ad 2"):
        wb[tab].cell(*cells["SQL"]).value = 1
        wb[tab].cell(*cells["Copilot"]).value = 2
    wb["Ad 1"][labels.DONE] = "yes"
    wb["Ad 1"][labels.OTHER] = "Looker, SPSS"
    wb.save(path)
    assert labels.read_labels(path) == {
        1: {"skills": {"SQL": 1, "Copilot": 2}, "other": ["Looker", "SPSS"]}
    }


def test_existing_sheet_is_never_overwritten(tmp_path):
    path = tmp_path / "labels.xlsx"
    path.write_bytes(b"labels")
    with pytest.raises(SystemExit):
        labels.main(["sheet", "ads.jsonl.gz", str(path)])
    assert path.read_bytes() == b"labels"


def test_second_round_is_always_the_same_twenty():
    assert labels.second_round(ads(100)) == labels.second_round(ads(100))
    assert len({a["nr"] for a in labels.second_round(ads(100))}) == 20


def test_sample_has_the_same_mix_in_every_ten(tmp_path):
    write_day(tmp_path, FRI, OLD, {"old0": "Python"})
    it = [ba(f"i{i}", f"Dev {i}") for i in range(30)]
    office = [{**ba(f"o{i}", f"Clerk {i}"), "_field": "Verwaltung"} for i in range(30)]
    other = [(f"x{i}", "Berlin, Germany") for i in range(10)]
    texts = {a["referenznummer"]: "Text" for a in it + office}
    write_day(tmp_path, MON, OLD + it + office, texts, arbeitnow=other)
    write_day(tmp_path, MON + timedelta(1), OLD + it + office, arbeitnow=other)
    proc.run(tmp_path)
    got = labels.draw_sample(tmp_path, 20)
    assert got == labels.draw_sample(tmp_path, 20)
    assert [a["nr"] for a in got] == list(range(1, 21))
    for block in (got[:10], got[10:]):
        assert Counter(a["stratum"] for a in block) == labels.PER_TEN
    assert not {a["ad_id"] for a in got} & {o["referenznummer"] for o in OLD}


def test_new_word_list_skills_do_not_move_the_mark_cells():
    """The sheet was built with word list v1: 79 skills, marks found by position."""
    cells = labels.skill_cells()
    assert len(cells) == 79
    assert "MCP" not in cells
