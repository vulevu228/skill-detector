# Milestones

A milestone is done when its "done when" list is true **and** its pre-mortem checks
(`docs/premortem.md`) are built and proven. Then: CHANGELOG entry + git tag.

| # | Tag | What | Done when |
|---|---|---|---|
| M0 | `v0.0-M0` | Live test of the BA Jobsuche API | Known and written in `docs/data_dictionary.md`: number of office-job ads in Germany, fields returned, whether full ad text is available, page/size limits, job-code field for salaries, rough LLM seconds per ad |
| M1 | `v0.1-M1` | Daily collector on the Pi 5 (BA + Arbeitnow + career pages + Adzuna summary) | 3 days in a row with `_COMPLETE` folders on the SSD; `runs.csv` shows 0 errors per source; memory limit proven; shape check runs; MB/day measured; side-pi backup excludes `landing/`, `bronze/`, `silver/`; HSJ history imported once |
| M2 | `v0.2-M2` | Bronze/silver **on the Pi 5** (daily 07:00 timer) | Duplicates removed by ad number and across sources; `first_seen` / `last_seen` per ad; "closed" only after 2 missing complete days; peak memory measured under its `MemoryMax`; tests pass |
| M3 | `v0.3-M3` | Skill finder v1 (word list) + gold **on the Pi 5** | `tests/tricky_skills.txt` passes; table skill x week x city, per source; first charts |
| M4 | `v0.4-M4` | Skill finder v2 (local LLM **on the PC**) + evaluation | PC pulls new ad texts when on, runs ~50 sample ads/day, copies results back; a week with the PC off is caught up; 100 hand-labelled ads; word list vs LLM scored (precision + recall); result in README |
| M5 | `v0.5-M5` | Salaries + dashboard | Entgeltatlas joined by job code; dashboard: top skills, rising skills, per city, salary per job type |
| M6 | `v1.0` | Publish | Aggregates only (groups >= 10 ads); portfolio card; LinkedIn post after 4-6 weeks of data |
| later | - | "AskJobs" MCP server | Ask questions about the skill data; feeds JobTime |
