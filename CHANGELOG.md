# Changelog

One entry per milestone. Newest first.

## [Unreleased]

### 2026-12-18 - M2 bronze + silver (in progress: closing ads needs days 2-3)
- `python -m skill_detector.process` on the Pi 5, `skill-detector-process.timer` 07:00 Berlin,
  `MemoryMax=800M`. First real run: 168,612 open ads, 19,027 cleaned texts, 21 s, peak 537 MB.
- Ads close after 2 missing complete days (only days their source was ok); versioned open-ads
  file so a crash redoes the day; duplicates grouped by company + title.
- 09:00 health report: new Skill Detector section (collector + processing).

### 2026-12-18 - M1 collector (in progress: needs 3 complete days)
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

### 2026-12-18 - M0 API test
- BA Jobsuche measured: 161,535 office-job ads (33 job fields), ~6,600 new/day, 10,000 results
  per search (split by job field + day), full text via `v4/jobdetails`, no KldB code in ads.
- Extra sources measured: Arbeitnow (4,618 ads), 26 company career feeds (2,413 ads),
  HamburgStudentJobs history (9,907 ads, 74 days). Adzuna summary calls still untested.
- Local LLM ~18 s per ad on CPU -> LLM on a small daily sample + 100 labelled ads only.

### 2026-12-17 - Skeleton
- Repo structure, README, AGENTS.md, pre-mortem (risk register), milestones, decisions.
- Leak guard (`scripts/guard_no_data.py`) used by pre-commit and CI; CI runs tests, ruff,
  the guard and a gitleaks secret scan.
