# Decisions

Short log: what was decided, why. Newest last. Every change to how the collector searches
gets a line here **and** a new `COLLECTOR_VERSION`.

| Date | Decision | Why |
|---|---|---|
| 2026-12-17 | Source: BA Jobsuche API | Public, free, Germany-wide; nobody publishes its **history** |
| 2026-12-17 | Scope: all of Germany | Bigger numbers, stronger story than one city |
| 2026-12-17 | Jobs: all office jobs, not only data/AI/IT | Allows the main question: how fast AI skills spread into normal office jobs |
| 2026-12-17 | Word list on all ads; local LLM only on data/AI/IT ads + a random sample of the rest | Keeps the big story while keeping PC time small (LLM time grows with ad volume) |
| 2026-12-17 | Local LLM (Ollama) instead of a paid API | Free, and ad texts never leave the PC |
| 2026-12-17 | Pi 5 collects, PC processes | Pi stays light (earlier Pi freezes came from memory pressure) |
| 2026-12-17 | Public repo from day 1, **no data** in it | Visible progress for recruiters; raw ads may contain personal names |
| 2026-12-17 | Name: Skill Detector | Chosen by the owner |
| 2026-12-18 | More sources: Arbeitnow + company career pages (Personio, Greenhouse, Lever, Ashby, SmartRecruiters) for full ad text; Adzuna only via summary calls (counts + salary per category) as a cross-check; HamburgStudentJobs `jobs.json` git history as Hamburg student backfill | BA alone is weak in tech/startup ads; extra sources add long texts for skill finding |
| 2026-12-18 | Not used: Adzuna ad search (~500-char snippets, 2,500 calls/month), JSearch (200 calls/month), Jooble (500 calls ever), Careerjet (needs visitor IP), Indeed/LinkedIn/StepStone (no API). Workday maybe later, from the Pi | Too few calls or too little text |
| 2026-12-18 | Trends counted **per source**, BA = official line; skills use all sources with a source tag + cross-source dedupe | A source outage must not look like falling demand; HSJ saw 48% duplicates from re-posted ads |
| 2026-12-18 | Office jobs = 33 BA job fields (28 core + 5 desk engineering), ~161,500 ads, ~6,600 new/day | Owner chose to include desk engineering |
| 2026-12-18 | BA collector: one search per job field per day (`veroeffentlichtseit=1`) | API returns max 10,000 results per search; each field stays below that |
| 2026-12-18 | Local LLM only on a small daily sample (~50 ads, ~15-20 min CPU) + the 100 hand-labelled ads; word list does the daily work on all ads | `llama3.2:3b` on CPU takes ~18 s per ad (2,500 chars); 1,000 IT ads/day would need ~5 h |
