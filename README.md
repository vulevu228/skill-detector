# Skill Detector

[![CI](https://github.com/vulevu228/skill-detector/actions/workflows/ci.yml/badge.svg)](https://github.com/vulevu228/skill-detector/actions/workflows/ci.yml)

**Which skills do German employers really ask for - and how fast is that changing?**

Skill Detector keeps a daily history of German office-job ads from the public job board of the
Bundesagentur für Arbeit (BA), finds the skills each ad asks for, and shows how demand moves per
skill, per city and per week. The big question behind it: *how fast do AI skills spread into
normal office jobs?*

> Status: **collecting daily since 2026-12-18**; the skill finder is being built. Progress is tracked as milestones below.
> This repository holds **code and docs only - never job-ad data** (see [Data & privacy](#data--privacy)).

---

## Pipeline

```
BA Jobsuche, Arbeitnow, company career pages, Adzuna (summary only)
        │ daily 06:00 Berlin
        ▼
Raspberry Pi 5 (runs 24/7)
  collector     → raw JSON.gz on the Pi's SSD (private)
  07:00 process → Polars bronze → silver → gold (Parquet)
                  skill finder v1: word list (all ads)
                  Postgres views → dashboard
        │ PC pulls ad texts when it is on
        ▼
PC (optional, catches up after days off)
  skill finder v2: local LLM on a small daily sample (~50 ads) + 100 hand-labelled ads
  results copied back to the Pi
```

The Pi 5 runs every daily step, so the pipeline does not depend on the PC being on. Only the
local LLM runs on the PC: it needs ~2.6 GB of memory (too much next to the Pi's other services)
and only reads saved ad texts, so missed days are caught up later.

---

## Milestones

| # | What | Status |
|---|---|---|
| M0 | Live test of the API: volumes, fields, limits | ✅ 2026-12-18 |
| M1 | Daily collector on the Pi 5 | ✅ 2026-12-22 |
| M2 | Bronze/silver: duplicates removed, `first_seen` / `last_seen` per ad | ✅ 2026-12-22 |
| M3 | Skill finder v1 (word list) + gold tables | ⏳ in progress |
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
