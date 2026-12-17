"""The tricky-skills file must stay machine-readable (the M3/M4 finders are tested against it)."""

from pathlib import Path

FILE = Path(__file__).parent / "tricky_skills.txt"


def load_cases():
    cases = []
    for line in FILE.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        head, text = line.split(" | ", 1)
        kind, skill = head.split(" ", 1)
        cases.append((kind, skill, text))
    return cases


def test_file_parses_and_has_both_kinds():
    cases = load_cases()
    kinds = {k for k, _, _ in cases}
    assert kinds == {"MUST", "MUST_NOT"}
    assert all(skill and text for _, skill, text in cases)
