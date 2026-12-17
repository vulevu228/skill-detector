# Skill Detector

[![CI](https://github.com/vulevu228/skill-detector/actions/workflows/ci.yml/badge.svg)](https://github.com/vulevu228/skill-detector/actions/workflows/ci.yml)

**Which skills do German employers really ask for - and how fast is that changing?**

Skill Detector keeps a daily history of German office-job ads from the public job board of the
Bundesagentur für Arbeit (BA), finds the skills each ad asks for, and shows how demand moves per
skill, per city and per week. The big question behind it: *how fast do AI skills spread into
normal office jobs?*

> Status: **skeleton** - no collector yet. Progress is tracked as milestones below.
> This repository holds **code and docs only - never job-ad data** (see [Data & privacy](#data--privacy)).

---

## Pipeline

```
BA Jobsuche API ──(daily, 06:00 Berlin)──► Raspberry Pi 5: collector
                                             raw JSON.gz on the Pi's SSD (private)
                                                     │ nightly copy
                                                     ▼
                                           PC: Polars bronze → silver → gold (Parquet)
                                               skill finder v1: word list (all ads)
                                               skill finder v2: local LLM (data/AI/IT ads + sample)
                                                     │
                                                     ▼
                                           Postgres views → dashboard
```

The Pi only does light web requests; every heavy step runs on the PC.

---

## Milestones

| # | What | Status |
|---|---|---|
| M0 | Live test of the API: volumes, fields, limits | ⏳ next |
| M1 | Daily collector on the Pi 5 | — |
| M2 | Bronze/silver: duplicates removed, `first_seen` / `last_seen` per ad | — |
| M3 | Skill finder v1 (word list) + gold tables | — |
| M4 | Skill finder v2 (local LLM) + measured comparison on hand-labelled ads | — |
| M5 | Salaries (BA Entgeltatlas) + dashboard | — |
| M6 | Publish results | — |

Details and "done when" rules: [docs/milestones.md](docs/milestones.md).
Risks found before building, and the check for each: [docs/premortem.md](docs/premortem.md).

---

## Repo layout

| Path | What |
|---|---|
| `src/skill_detector/` | Python package: `collector`, `bronze`, `silver`, `gold`, `skills` |
| `tests/` | pytest tests, incl. `tricky_skills.txt` (cases the skill finder must get right) |
| `scripts/guard_no_data.py` | Blocks data files, big files and secrets - used by pre-commit **and** CI |
| `pi/` | systemd service + timer drafts for the Pi 5 |
| `docs/` | milestones, pre-mortem (risk register), decisions, data dictionary |
| `AGENTS.md` | Rules for AI coding agents working in this repo |

---

## Run it

```bash
python -m venv .venv
.venv/Scripts/activate            # Linux / Pi: source .venv/bin/activate
pip install -e ".[dev]"
pre-commit install                # blocks data files before they reach a commit
pytest -q
```

---

## Data & privacy

- Source: public job ads from the [BA Jobsuche](https://www.arbeitsagentur.de/jobsuche/) job board.
- Raw ads can contain contact names, so **raw data never enters this repository**. Only code,
  docs and (from M6) aggregated numbers are published.
- Coverage: only ads posted on the BA job board - not the whole German job market.
- Three layers stop leaks: a pre-commit hook on the PC, GitHub push protection, and CI.

---

## License

Code: [MIT](LICENSE).
