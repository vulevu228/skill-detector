"""M4: 100 ads to label by hand - the answer key for the word list and the LLM.

On the Pi:  python -m skill_detector.labels sample OUT.jsonl.gz     (needs the silver folder)
On the PC:  python -m skill_detector.labels sheet  IN.jsonl.gz OUT.xlsx [--second-round]

Both files hold real ad texts: keep them outside the repository. The sheet never shows what the
word list found, otherwise the labels would just agree with it. Rules: docs/labelling_rules.md.
"""

from __future__ import annotations

import argparse
import gzip
import json
import random
import sys
import textwrap
from datetime import date, timedelta
from pathlib import Path

import polars as pl

from .gold.build import _german_only, _places
from .silver.build import load_state
from .skills.wordlist import SKILLS

SEED = 2026
PER_TEN = {"BA: IT and data": 4, "BA: other office jobs": 4, "Arbeitnow + career pages": 2}
IT_FIELDS = [
    "Informatik",
    "Softwareentwicklung und Programmierung",
    "IT-Netzwerktechnik, -Administration, -Organisation",
    "IT-Systemanalyse, -Anwendungsberatung und -Vertrieb",
    "Mathematik und Statistik",
]
ASKED, MENTIONED = 1, 2


def draw_sample(root: Path, n: int = 100) -> list[dict]:
    """Random new ads (not from the first collection day: those are not all fetched yet).

    Every block of ten has the same mix, so stopping after 30 or 60 ads still works.
    """
    open_file = root / "silver" / load_state(root)["open_file"]
    days = sorted((root / "silver" / "texts").glob("date=*"))
    first = date.fromisoformat(days[0].name.split("=", 1)[1])
    cols = ["source", "ad_id", "title", "company", "city", "field", "first_seen", "dup_group"]
    cols += ["plz", "region"]
    ads = pl.read_parquet(open_file, columns=cols).filter(
        pl.col("first_seen") >= first + timedelta(days=1)
    )
    ads = _german_only(ads, _places(open_file)).with_columns(
        pl.when(pl.col("source") != "ba")
        .then(pl.lit("Arbeitnow + career pages"))
        .when(pl.col("field").cast(pl.String).is_in(IT_FIELDS))
        .then(pl.lit("BA: IT and data"))
        .otherwise(pl.lit("BA: other office jobs"))
        .alias("stratum")
    )
    texts = pl.concat(
        [pl.read_parquet(d / "part.parquet", columns=["source", "ad_id", "text"]) for d in days]
    ).with_columns(pl.col("source").cast(pl.String))
    ads = (
        ads.join(texts.unique(["source", "ad_id"]), on=["source", "ad_id"])
        .sort("source", "ad_id")
        .unique("dup_group", keep="first", maintain_order=True)
        .drop("dup_group", "field")
    )
    rng = random.Random(SEED)
    picks = {}
    for name, k in PER_TEN.items():
        rows = ads.filter(pl.col("stratum") == name)
        chosen = rng.sample(range(rows.height), k * n // 10)
        picks[name] = [{**rows.row(i, named=True), "stratum_ads": rows.height} for i in chosen]
    out = []
    for block in range(n // 10):
        ten = [r for name, k in PER_TEN.items() for r in picks[name][block * k : (block + 1) * k]]
        rng.shuffle(ten)
        out += ten
    return [{"nr": i, **r, "first_seen": str(r["first_seen"])} for i, r in enumerate(out, 1)]


# --- workbook ---
FIRST_ROW = 5
SHEET_SKILLS = [s for s in SKILLS if s.since == 1]  # fixed: a new skill would move the mark cells
SKILL_COLS = (3, 5, 7)  # skill names in C, E, G; the marks go in D, F, H
COLUMNS = (
    ("AI", "Office", "Business software", "Languages", "Other"),
    ("Programming", "Marketing & design", "Engineering"),
    ("Data", "Cloud & IT", "Methods"),
)
DONE, OTHER = "H2", "C39"
RULES = [
    ("What to do", None),
    ("Read the ad on the left. On the right, type a number next to every skill you find.", None),
    ("1", "The job asks for it or uses it: a requirement, a nice-to-have, or part of the tasks."),
    ("2", "Only mentioned: about the company, its products, its customers or a benefit."),
    ("empty", "Not in the ad."),
    ("Then type yes in the Done cell. Ads without Done = yes are not counted.", None),
    ("Rules for unclear cases", None),
    ("Written, not guessed", "Only mark what the text says. 'Data analyst' alone is not SQL."),
    ("Both 1 and 2 fit", "Use 1."),
    ("Name and general word", "SAP does not count as 'ERP system' unless ERP is written too."),
    ("Lists", "'MS Office (Word, Excel)' = MS Office and Excel. 'Excel' alone = only Excel."),
    ("AI (general)", "KI, AI or künstliche Intelligenz in any form. ChatGPT alone = only ChatGPT."),
    ("Statistics", "1 only for statistical methods or knowledge. Keeping office statistics = 2."),
    ("English", "1 if the job needs English. An ad that is just written in English = empty."),
    ("German (stated)", "1 if the ad says German is needed. An ad just written in German = empty."),
    ("Bookkeeping", "Buchhaltung, Buchführung or accounting. 1 if it is a task or a requirement."),
    ("Negatives", "'Kein Führerschein erforderlich' = empty."),
    ("Other skills", "Tools or knowledge missing from the list: type them, separated by commas."),
    ("Not sure", "Take the first answer that feels right and go on. No looking things up."),
    ("Do not", "Do not look at the word-list results before all ads are done."),
]


def _layout() -> list[list[tuple[str, bool]]]:
    """Three columns of (text, is_header)."""
    cols = []
    for groups in COLUMNS:
        cols.append([])
        for g in groups:
            cols[-1] += [(g, True)] + [(s.name, False) for s in SHEET_SKILLS if s.group == g]
    return cols


def skill_cells() -> dict[str, tuple[int, int]]:
    """skill -> (row, column) of its mark cell, the same on every ad tab."""
    return {
        text: (FIRST_ROW + r, col + 1)
        for col, items in zip(SKILL_COLS, _layout(), strict=True)
        for r, (text, header) in enumerate(items)
        if not header
    }


def write_sheet(ads: list[dict], path: Path) -> None:
    from openpyxl import Workbook
    from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
    from openpyxl.formatting.rule import CellIsRule, FormulaRule
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Protection, Side
    from openpyxl.worksheet.datavalidation import DataValidation

    fill = {
        k: PatternFill("solid", start_color=v, end_color=v)
        for k, v in {
            "head": "1F3A4D",
            "group": "DCE6EC",
            "input": "FFF9DB",
            "one": "BFE3C6",
            "two": "F6D9A8",
        }.items()
    }
    line = Side(style="thin", color="C9C9C9")
    box = Border(left=line, right=line, top=line, bottom=line)
    link = Font(color="1F5FBF", underline="single")
    free = Protection(locked=False)

    def put(ws, ref, value, **style):
        c = ws[ref] if isinstance(ref, str) else ws.cell(*ref)
        c.value = ILLEGAL_CHARACTERS_RE.sub(" ", value) if isinstance(value, str) else value
        if isinstance(value, str) and not style.pop("formula", False):
            c.data_type = "s"  # an ad line starting with "=" is text, not a formula
        for k, v in style.items():
            setattr(c, k, v)
        return c

    def goto(ws, ref, tab, text):
        put(ws, ref, text, font=link)
        ws[ref].hyperlink = f"#'{tab}'!A1"
        ws[ref].font = link

    wb = Workbook()
    start = wb.active
    start.title = "Start"
    rules = wb.create_sheet("Rules")
    cells = skill_cells()
    last = max(r for r, _ in cells.values())
    marks = [f"{c}{FIRST_ROW}:{c}{last}" for c in "DFH"]
    assert last < int(OTHER[1:]) - 1

    put(start, "A1", "Skill Detector - ads to label by hand", font=Font(bold=True, size=16))
    put(
        start,
        "A2",
        "Read the Rules tab first, then click an ad. Do them in order, 10 to 20 at a time.",
    )
    put(
        start,
        "A3",
        f'=COUNTIF(F6:F{5 + len(ads)},"yes")&" of {len(ads)} ads done"',
        formula=True,
        font=Font(bold=True, size=12),
    )
    goto(start, "C3", "Rules", "Open the rules")
    heads = ["Ad", "Job title", "Company", "Skills marked 1", "Skills marked 2", "Done"]
    for c, h in enumerate(heads, 1):
        put(start, (5, c), h, font=Font(bold=True, color="FFFFFF"), fill=fill["head"])
    for col, w in zip("ABCDEF", (8, 70, 45, 16, 16, 8), strict=True):
        start.column_dimensions[col].width = w
    start.freeze_panes = "A6"

    rules.column_dimensions["A"].width = 26
    rules.column_dimensions["B"].width = 95
    for r, (a, b) in enumerate(RULES, 1):
        title = b is None and not a.endswith(".")
        put(rules, (r, 1), a, font=Font(bold=title or b is not None, size=14 if title else 11))
        if b:
            put(rules, (r, 2), b, alignment=Alignment(wrap_text=True, vertical="top"))

    tabs = [f"Ad {a['nr']}" for a in ads]
    for i, (ad, tab) in enumerate(zip(ads, tabs, strict=True)):
        ws = wb.create_sheet(tab)
        put(ws, "A1", ad["title"] or "(no title)", font=Font(bold=True, size=14))
        put(ws, "A2", " · ".join(x for x in (ad["company"], ad["city"]) if x))
        put(
            ws,
            "A3",
            "1 = the job asks for it or uses it     2 = only mentioned     empty = not there",
            font=Font(bold=True, color="8A5A00"),
        )
        goto(ws, "C1", "Start", "Overview")
        goto(ws, "E1", "Rules", "Rules")
        if i + 1 < len(tabs):
            goto(ws, "G1", tabs[i + 1], "Next ad >")
        put(ws, "G2", "Done? Type yes", font=Font(bold=True))
        put(ws, DONE, None, fill=fill["input"], border=box, protection=free)
        for c in range(1, 9):
            ws.cell(4, c).fill = fill["head"]
        put(ws, "A4", "Ad text", font=Font(bold=True, color="FFFFFF"))
        put(ws, "C4", "Skills", font=Font(bold=True, color="FFFFFF"))
        r = FIRST_ROW
        for para in (ad["text"] or "").splitlines():
            for part in textwrap.wrap(para, 105):  # blank lines dropped: less scrolling
                put(ws, (r, 1), part)
                r += 1
        for col, items in zip(SKILL_COLS, _layout(), strict=True):
            for k, (text, header) in enumerate(items):
                put(ws, (FIRST_ROW + k, col), text, font=Font(bold=header))
                if header:
                    for c in (col, col + 1):
                        ws.cell(FIRST_ROW + k, c).fill = fill["group"]
        for row, col in cells.values():
            put(
                ws,
                (row, col),
                None,
                fill=fill["input"],
                border=box,
                protection=free,
                alignment=Alignment(horizontal="center"),
            )
        above = f"C{int(OTHER[1:]) - 1}"
        put(ws, above, "Other skills not in the list (separate with commas)", font=Font(bold=True))
        ws.merge_cells(f"{OTHER}:H{int(OTHER[1:]) + 1}")
        put(
            ws,
            OTHER,
            None,
            fill=fill["input"],
            protection=free,
            alignment=Alignment(wrap_text=True, vertical="top"),
        )
        for col, w in {"A": 96, "B": 2, "C": 22, "D": 5, "E": 22, "F": 5, "G": 22, "H": 6}.items():
            ws.column_dimensions[col].width = w
        only12 = DataValidation(type="list", formula1='"1,2"', allow_blank=True, showDropDown=True)
        only12.error, only12.errorTitle = "Type 1 or 2, or leave it empty.", "Skill mark"
        yes = DataValidation(type="list", formula1='"yes"', allow_blank=True)
        yes.error, yes.errorTitle = "Type yes when the ad is finished.", "Done"
        for dv in (only12, yes):
            dv.showErrorMessage = True
            ws.add_data_validation(dv)
        yes.add(DONE)
        for m in marks:
            only12.add(m)
            ws.conditional_formatting.add(m, CellIsRule("equal", ["1"], fill=fill["one"]))
            ws.conditional_formatting.add(m, CellIsRule("equal", ["2"], fill=fill["two"]))
        ws.freeze_panes = "A5"
        ws.sheet_view.showGridLines = False
        ws.protection.sheet = True  # no password: only stops typing over the ad by accident

        row = 6 + i
        goto(start, f"A{row}", tab, tab)
        put(start, (row, 2), ad["title"])
        put(start, (row, 3), ad["company"])
        for c, value in ((4, ASKED), (5, MENTIONED)):
            total = "+".join(f"COUNTIF('{tab}'!{m},{value})" for m in marks)
            put(start, (row, c), f"={total}", formula=True)
        put(start, (row, 6), f'=IF(\'{tab}\'!{DONE}="yes","yes","")', formula=True)
    start.conditional_formatting.add(
        f"A6:F{5 + len(ads)}", FormulaRule(formula=['$F6="yes"'], fill=fill["one"])
    )
    wb.save(path)


def read_labels(path: Path) -> dict[int, dict]:
    """Finished ads only: {ad number: {"skills": {name: 1 or 2}, "other": [names]}}."""
    from openpyxl import load_workbook

    out = {}
    for ws in load_workbook(path).worksheets:
        if not ws.title.startswith("Ad ") or str(ws[DONE].value or "").strip().lower() != "yes":
            continue
        marks = {s: ws.cell(r, c).value for s, (r, c) in skill_cells().items()}
        out[int(ws.title[3:])] = {
            "skills": {s: int(v) for s, v in marks.items() if v not in (None, "")},
            "other": [x.strip() for x in str(ws[OTHER].value or "").split(",") if x.strip()],
        }
    return out


def second_round(ads: list[dict], n: int = 20) -> list[dict]:
    """The same 20 ads every time, to label again a week later (pre-mortem R4.4)."""
    return sorted(random.Random(SEED + 1).sample(ads, n), key=lambda a: a["nr"])


def main(argv: list[str] | None = None) -> int:
    from .collector import config as C

    ap = argparse.ArgumentParser(description="Ads to label by hand")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("sample")
    s.add_argument("out", type=Path)
    s.add_argument("--root", type=Path, default=C.DATA_ROOT)
    x = sub.add_parser("sheet")
    x.add_argument("ads", type=Path)
    x.add_argument("out", type=Path)
    x.add_argument("--second-round", action="store_true", help="20 ads to label again")
    a = ap.parse_args(argv)
    if a.out.exists():
        ap.error(f"{a.out} exists - labels in it would be lost, choose another name")
    if a.cmd == "sample":
        with gzip.open(a.out, "wt", encoding="utf-8") as fh:
            for ad in draw_sample(a.root):
                fh.write(json.dumps(ad, ensure_ascii=False) + "\n")
    else:
        with gzip.open(a.ads, "rt", encoding="utf-8") as fh:
            ads = [json.loads(line) for line in fh]
        write_sheet(second_round(ads) if a.second_round else ads, a.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
