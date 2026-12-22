"""M3 word-list finder: every tricky case must pass (pre-mortem R3.1)."""

from __future__ import annotations

import polars as pl
import pytest
from test_tricky_skills_file import load_cases

from skill_detector.skills.scan import find_skills
from skill_detector.skills.wordlist import SKILLS


def skills_in(text: str) -> list[str]:
    return find_skills(pl.DataFrame({"text": [text]}))["skills"][0].to_list()


@pytest.mark.parametrize("kind, skill, text", load_cases())
def test_tricky_case(kind, skill, text):
    assert (skill in skills_in(text)) == (kind == "MUST")


def test_every_tricky_skill_exists_in_the_word_list():
    names = [s.name for s in SKILLS]
    assert len(names) == len(set(names))
    assert {skill for _, skill, _ in load_cases()} <= set(names)


def test_no_skill_and_no_text_give_an_empty_list():
    df = find_skills(pl.DataFrame({"text": ["Wir freuen uns auf Sie!", None]}))
    assert df["skills"].to_list() == [[], []]
