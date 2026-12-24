# Changelog

One entry per milestone. Newest first.

## [Unreleased]

### 2026-12-24 - Word list v2
- New skills: AI agents, MCP, RAG, Knowledge graph (83 in total). All saved ad texts are searched
  again on the next run. The M4 label sheet stays on the 79 skills of v1.

### 2026-12-22 - M4 labelling sheet (labels still to do)
- `python -m skill_detector.labels`: draws 100 random ads and builds an Excel workbook (kept
  outside the repo); rules in `docs/labelling_rules.md`.

### 2026-12-22 - M3 skill finder + gold (in progress: charts missing)
- Fixed: BA ads in Austria, Switzerland etc. (~4 %) were counted as Germany.
- Word list v1 (`skills/wordlist.py`), run on every saved ad text; 35 tricky cases pass.
- Gold tables: skill x week x city and skill x city for open jobs, per source.
- Real data on the Pi 5: 69,434 ad texts searched in 39 s, memory peak 232 MB.

## v0.2-M2 - 2026-12-22 - Cleaning

### 2026-12-22 - Returning ads + safety checks
- Fixed: an ad that came back after closing was stored as new. It now keeps its first day;
  new column `reopened`. All 5 days replayed: 84 ads corrected, every other row unchanged.
- New shape check per source and day (`process/checks.py`), slow-run warning in the collector,
  UTC enforced by linter rule + tests.
- Closing proven on real days: 6,581 closings; processing peak 561 MB of the 800 MB cap.

### 2026-12-18 - Bronze + silver
- `python -m skill_detector.process` on the Pi 5, `skill-detector-process.timer` 07:00 Berlin,
  `MemoryMax=800M`. First real run: 168,612 open ads, 19,027 cleaned texts, 21 s, peak 537 MB.
- Ads close after 2 missing complete days (only days their source was ok); versioned open-ads
  file so a crash redoes the day; duplicates grouped by company + title.
- 09:00 health report: new Skill Detector section (collector + processing).

## v0.1-M1 - 2026-12-22 - Collector

- Done: 5 complete days in a row (2026-12-18 to 12-22), the last 4 with 0 errors in all
  4 sources; ~35 MB of raw files per day; memory peak 147 MB of the 200 MB cap.

### 2026-12-18 - First version
- Collector for BA (full daily list of 161,541 office ads, exact splits under the 10,000
  limit), Arbeitnow, 26 company career feeds and Adzuna summary calls (skipped until keys exist).
- Installed on the Pi 5: `skill-detector-collect.timer` daily 06:00 Berlin, `MemoryMax=200M`
  (limit proven: a 40 MB test job was killed). First run 2026-12-18 10:30-11:20 CET: complete,
  all sources ok (Adzuna skipped); BA 161,570 ads (161,591 expected), 11,990 texts, 149,580 still
  without text; Arbeitnow 4,402; career pages 2,640; 44 MB on disk; memory peak 137 MB.
- side-pi backup excludes `skilldetector/landing`, `bronze`, `silver`.
- HamburgStudentJobs history imported: 10,343 ads from 83 days (2026-09-27 -> 2026-12-18).
- Leak guard now also catches v6 API dumps (`"referenznummer"`).
- Adzuna keys added 2026-12-18 13:47 +03 in the Pi 5 `.env` (read by both services). Same free
  account as HamburgStudentJobs: 250 calls/day, 2,500/month shared (HSJ ~13/day, this ~31/day).
  First run with keys: 2026-12-19 06:00 Berlin - tested ok: 30/30 items, 0 errors, 31 calls.

## v0.0-M0 - 2026-12-18 - API test
- BA Jobsuche measured: 161,535 office-job ads (33 job fields), ~6,600 new/day, 10,000 results
  per search (split by job field + day), full text via `v4/jobdetails`, no KldB code in ads.
- Extra sources measured: Arbeitnow (4,618 ads), 26 company career feeds (2,413 ads),
  HamburgStudentJobs history (9,907 ads, 74 days). Adzuna summary calls still untested.
- Local LLM ~18 s per ad on CPU -> LLM on a small daily sample + 100 labelled ads only.

### 2026-12-17 - Skeleton
- Repo structure, README, AGENTS.md, pre-mortem (risk register), milestones, decisions.
- Leak guard (`scripts/guard_no_data.py`) used by pre-commit and CI; CI runs tests, ruff,
  the guard and a gitleaks secret scan.
