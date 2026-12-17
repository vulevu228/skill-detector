# Milestones

A milestone is done when its "done when" list is true **and** its pre-mortem checks
(`docs/premortem.md`) are built and proven. Then: CHANGELOG entry + git tag.

| # | Tag | What | Done when |
|---|---|---|---|
| M0 | `v0.0-M0` | Live test of the BA Jobsuche API | Known and written in `docs/data_dictionary.md`: number of office-job ads in Germany, fields returned, whether full ad text is available, page/size limits, job-code field for salaries, rough LLM seconds per ad |
| M1 | `v0.1-M1` | Daily collector on the Pi 5 | 3 days in a row with `_COMPLETE` folders on the SSD; `runs.csv` shows 0 errors; memory limit proven; shape check runs |
| M2 | `v0.2-M2` | Copy to PC + bronze/silver | Duplicates removed by ad number; `first_seen` / `last_seen` per ad; "closed" only after 2 missing complete days; tests pass |
| M3 | `v0.3-M3` | Skill finder v1 (word list) + gold | `tests/tricky_skills.txt` passes; table skill x week x city; first charts |
| M4 | `v0.4-M4` | Skill finder v2 (local LLM) + evaluation | 100 hand-labelled ads; word list vs LLM scored (precision + recall); result in README |
| M5 | `v0.5-M5` | Salaries + dashboard | Entgeltatlas joined by job code; dashboard: top skills, rising skills, per city, salary per job type |
| M6 | `v1.0` | Publish | Aggregates only (groups >= 10 ads); portfolio card; LinkedIn post after 4-6 weeks of data |
| later | - | "AskJobs" MCP server | Ask questions about the skill data; feeds JobTime |
