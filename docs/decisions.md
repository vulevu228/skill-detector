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
| 2026-12-17 | Pi 5 collects, PC processes | Pi stays light (earlier Pi freezes came from memory pressure). **Replaced 2026-12-18, see below** |
| 2026-12-17 | Public repo from day 1, **no data** in it | Visible progress for recruiters; raw ads may contain personal names |
| 2026-12-17 | Name: Skill Detector | Chosen by the owner |
| 2026-12-18 | More sources: Arbeitnow + company career pages (Personio, Greenhouse, Lever, Ashby, SmartRecruiters) for full ad text; Adzuna only via summary calls (counts + salary per category) as a cross-check; HamburgStudentJobs `jobs.json` git history as Hamburg student backfill | BA alone is weak in tech/startup ads; extra sources add long texts for skill finding |
| 2026-12-18 | Not used: Adzuna ad search (~500-char snippets, 2,500 calls/month), JSearch (200 calls/month), Jooble (500 calls ever), Careerjet (needs visitor IP), Indeed/LinkedIn/StepStone (no API). Workday maybe later, from the Pi | Too few calls or too little text |
| 2026-12-18 | Trends counted **per source**, BA = official line; skills use all sources with a source tag + cross-source dedupe | A source outage must not look like falling demand; HSJ saw 48% duplicates from re-posted ads |
| 2026-12-18 | Office jobs = 33 BA job fields (28 core + 5 desk engineering), ~161,500 ads, ~6,600 new/day | Owner chose to include desk engineering |
| 2026-12-18 | BA collector: one search per job field per day (`veroeffentlichtseit=1`) | API returns max 10,000 results per search; each field stays below that. **Replaced the same day by the full daily list (collector v1, below)** |
| 2026-12-18 | **Pi 5 runs every daily step** (collect 06:00, bronze/silver/gold + word list + Postgres 07:00); PC runs only the LLM sample and catches up when it is on | Pipeline must run 24/7 without the PC. Pi 5 had 3,228 of 4,049 MB free, load 0.5 on 4 cores, 150 GB SSD free (checked 2026-12-18). The old "heavy work on the PC" rule was made for the 1 GB Pi 4 |
| 2026-12-18 | LLM stays on the PC | `llama3.2:3b` needs ~2.6 GB memory -> would leave < 1 GB for Postgres + ~20 services (Pi freezes in Nov 2026 came from memory pressure); a small model on the Pi can be tested after New Year |
| 2026-12-18 | side-pi backup: only `gold/` + `runs.csv`; raw `landing/`, `bronze/`, `silver/` left out | side-pi SD card is 74% full. Accepted risk: raw ads exist only on the Pi 5 SSD and cannot be fetched again (BA lists only current ads) |
| 2026-12-18 | Local LLM only on a small daily sample (~50 ads, ~15-20 min CPU) + the 100 hand-labelled ads; word list does the daily work on all ads | `llama3.2:3b` on CPU takes ~18 s per ad (2,500 chars); 1,000 IT ads/day would need ~5 h |
| 2026-12-18 | Collector v1 (`COLLECTOR_VERSION = 1`): BA full daily list of the 33 office fields; a search over 10,000 is split by `pav` x `zeitarbeit`, then by `befristung` (1/2/3) | Each split adds up exactly to its parent (checked live: 11,008 of 11,008 ads). Splitting by state does not work (place names are looked up loosely), 200 km city circles reached only 92.5 % |
| 2026-12-18 | Full list every day (not only new ads) | Needed to see when an ad closes (`last_seen`); ~21 MB/day compressed |
| 2026-12-18 | BA ad texts: only ads without a saved text, newest first, max 12,000/day | ~6,600 new office ads/day; the first-day backlog of ~161,000 is worked off over the following weeks while old ads close |
| 2026-12-18 | Day = UTC date of the run; `_COMPLETE` only after a full run; `--only` test runs never complete a day nor save text indexes | A half or test run must never look like a real day |
| 2026-12-18 | Processing cap 800M (was planned 500M) | 500M fired on the first Pi run; after slimming the real peak is 521-565 MB incl. file cache for ~168,600 open ads; Pi had 3,228 MB free and the collector is done before 07:00 |
| 2026-12-18 | Silver keeps BA `url` empty (always `.../jobsuche/jobdetail/<ad_id>`), repeated text columns as categories, duplicate key as a hash (`dup_group`) | Memory on the Pi; the hash is only compared within one day's file |
| 2026-12-18 | Open ads in versioned files `silver/ads_open/as_of=D.parquet`, `_state.json` written last | A crash at any point redoes the day from yesterday's file; never applies a day twice |
| 2026-12-22 | An ad listed again after closing is the same ad: `first_seen` and `days_seen` carry on, `reopened` counts returns; closings older than 90 days are not searched | 84 of 6,581 closed ads came back within 2 days and were counted as new. 90 days keeps memory flat |
| 2026-12-22 | A failed shape check ends processing with exit code 1 but still stores the day | The health report shows it the same morning; raw files allow a replay with `--rebuild` |
| 2026-12-22 | The same job (company + title) counts once for Germany and once in each city | One employer posting a job in 200 cities must not count 200 times; per city it is a real local offer |
| 2026-12-22 | Trend table counts new jobs per week (`first_seen`), without the first collection day | On 2026-12-18 every ad looked new; open jobs change slowly and hide trends |
| 2026-12-22 | Word list v1: 79 skills in 11 groups | Covers office, business software, IT and AI |
| 2026-12-24 | Word list v2: + AI agents, MCP, RAG, Knowledge graph (83 skills); the M4 label sheet keeps the 79 v1 skills | They show how AI work spreads. The sheet finds marks by cell position, so new skills would shift the labels; for the same reason the 4 new skills are not scored in M4 |
| 2026-12-22 | Labels have two marks: 1 = asked for or used, 2 = only mentioned | The word list finds mentions; two marks show how often a mention is a real requirement |
