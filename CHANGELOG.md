# Changelog

One entry per milestone. Newest first.

## [Unreleased]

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
