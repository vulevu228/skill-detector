# Data dictionary

Every column: name, type, unit, meaning. Filled from M0 on (first live API test).

## API facts (M0)

All numbers from live calls on 2026-12-18. "Ads" = job ads listed on the source at that
moment, not jobs in the German economy.

### BA Jobsuche (main source, official trend line)

Base `https://rest.arbeitsagentur.de/jobboerse/jobsuche-service/pc`, header `X-API-Key: jobboerse-jobsuche`.

| Fact | Value | Checked on |
|---|---|---|
| All ads in Germany (any type) | 990,105 | 2026-12-18 |
| Work ads (`angebotsart=1`, no apprenticeships/internships) | 769,021 (575,865 without temp agencies, `zeitarbeit=false`) | 2026-12-18 |
| Office-job ads in Germany (total) | **161,535** = 33 job fields (`berufsfeld`), list below | 2026-12-18 |
| New office-job ads per day (`veroeffentlichtseit=1`) | 6,629; largest single field 775/day | 2026-12-18 |
| Max results per search | **10,000** (page x size; page 101 @ size 100 and page 21 @ size 500 -> HTTP 400 "Ergebnismenge überschritten"); max size 500 (1000 -> 400) | 2026-12-18 |
| Plan to stay under the cap | One search per job field per day with `veroeffentlichtseit=1`; every field < 10,000/day | 2026-12-18 |
| Cap check (R0.1) | API total = distinct ads received for 3 fields: Verkauf 1,643/1,643, Büro und Sekretariat 633/633, Informatik 263/263 | 2026-12-18 |
| Full ad text available? | **Yes**: `GET /v4/jobdetails/{base64(referenznummer)}` -> `stellenangebotsBeschreibung` (Markdown-like). 40/40 IT ads OK, median 2,710 chars, min 1,834, 0 empty, median 0.1 s per call | 2026-12-18 |
| Ads via partner portals | 40/40 tested IT ads have `allianzpartnerName` set; texts were full length. Whether that holds for all fields: check in M1 | 2026-12-18 |
| Job-code field (KldB) for salaries | **Not in the ad.** Ads carry `hauptberufId` (BERUFENET id, e.g. 90759) + `hauptberuf` (name). Entgeltatlas needs KldB 2010 -> M5 needs a BERUFENET-id -> KldB lookup | 2026-12-18 |
| Facets | `facetten=berufsfeld` returns ad counts for all 144 job fields in one call | 2026-12-18 |
| Local LLM seconds per ad | **~18 s** warm, ~24 s incl. model load (`llama3.2:3b`, Ollama 0.40.5, 100% CPU, ad cut to 2,500 chars, `num_ctx` 2048, `num_predict` 256). Without these caps 4 ads did not finish in 10 min | 2026-12-18 |

Useful list fields (`/v6/jobs`): `referenznummer`, `stellenangebotsTitel`, `firma`, `hauptberuf`,
`alleBerufe`, `stellenlokationen[].adresse` (plz, ort, region) + `breite`/`laenge`,
`datumErsteVeroeffentlichung`, `aenderungsdatum`, `eintrittszeitraum`, `vertragsdauer`,
`verguetungsangabe`, `festgehalt` / `gehaltsspanneVon|Bis`, `istGeringfuegigeBeschaeftigung`,
`arbeitgeberKundennummerHash`. Details add `hauptberufId`, `homeofficemoeglich`, `homeofficetyp`,
`arbeitszeit*`, `allianzpartnerName|Url`, `stellenangebotsBeschreibung`.

**Office-job fields (33).** Core (28, 135,581 ads): Informatik; Softwareentwicklung und Programmierung;
IT-Netzwerktechnik, -Administration, -Organisation; IT-Systemanalyse, -Anwendungsberatung und -Vertrieb;
Mathematik und Statistik; Büro und Sekretariat; Einkauf und Vertrieb; Kaufleute - Verkehr und Logistik;
Personalwesen und -dienstleistung; Rechnungswesen, Controlling und Revision; Steuerberatung;
Rechtsberatung, -sprechung und -ordnung; Unternehmensorganisation und -strategie; Geschäftsführung und Vorstand;
Versicherungs- und Finanzdienstleistungen; Verwaltung; Werbung und Marketing; Öffentlichkeitsarbeit;
Redaktion und Journalismus; Verlags- und Medienwirtschaft; Medien-, Dokumentations- und Informationsdienste;
Immobilienwirtschaft und Facility-Management; Wirtschaftswissenschaften; Veranstaltungsservice und -management;
Gesellschaftswissenschaften; Geisteswissenschaften; Technische Mediengestaltung; Umweltmanagement und -beratung.
Desk engineering (5, 25,954 ads): Technische Produktionsplanung und -steuerung; Technische Forschung und Entwicklung;
Technisches Zeichnen, Konstruktion und Modellbau; Bauplanung und -überwachung, Architektur; Produkt- und Industriedesign.

### Other sources (full ad text for skill finding; counted per source, never added to BA trends)

| Source | Fact | Checked on |
|---|---|---|
| Arbeitnow (`https://www.arbeitnow.com/api/job-board-api`, no key) | 4,618 ads, 300 per page, follow `links.next`; 65 s with 1.5 s pause; full text median 6,782 chars; fields `slug`, `company_name`, `title`, `description`, `tags`, `job_types`, `location`, `remote`, `url`, `created_at` | 2026-12-18 |
| Company career pages (26 feeds from HamburgStudentJobs: 10 Greenhouse, 9 Personio, 4 Ashby, 2 SmartRecruiters, 1 Lever) | 2,413 ads, ~585 in Germany (rough location match); full text median 6,910 chars; 0 failures. SmartRecruiters needs 1 extra call per ad for text. 8 Workday feeds not tested (block GitHub IPs; Pi only) | 2026-12-18 |
| Adzuna summary calls (histogram / history) | **Keys tested ok 2026-12-19** (first run 06:00 Berlin: 30/30 items, 0 errors, 31 calls): app id + key in the Pi 5 `.env` since 2026-12-18 (same account as the HamburgStudentJobs GitHub secrets; free plan 250 calls/day, 2,500/month, shared). | done |
| HamburgStudentJobs history (`docs/data/jobs.json` git history) | 105 commits on 74 days, 2026-09-27 -> 2026-12-09 (local clone); 9,907 distinct ads, 3,419 with `skills` filled; board 711-4,423 ads; no ad text. Hamburg + student level only | 2026-12-18 |

## Landing files (M1, on the Pi 5 SSD `/mnt/ssd/skilldetector/`)

All dates are UTC. One folder per collector run day: `landing/date=YYYY-MM-DD/`.

| File | One row = | Written | Notes |
|---|---|---|---|
| `ba/list.jsonl.gz` | one live BA office ad (raw `/v6/jobs` item) + `_field` (job field searched) + `_cv` (collector version) | every day, full list | an ad listed under two fields is kept once (first field) |
| `ba/details.jsonl.gz` | one BA ad text (raw `/v4/jobdetails`) + `referenznummer` + `_cv` | only ads without a saved text, newest first, max 12,000/day | |
| `arbeitnow/list.jsonl.gz` | one Arbeitnow ad without `description` + `_cv` | every day, full list | key `slug` |
| `arbeitnow/details.jsonl.gz` | one full Arbeitnow ad (with `description`) | new slugs only | |
| `ats/list.jsonl.gz` | one career-page posting: `_id` (`ats:slug:id`), `_company`, title, location, date, url | every day | |
| `ats/details.jsonl.gz` | the full raw posting (with text) | new `_id`s only | Personio XML converted to a dict |
| `adzuna/categories.jsonl.gz` | one Adzuna category: `count` (ads in Germany), `mean_salary_eur` | daily (keys set on the Pi since 2026-12-18) | cross-check only |
| `manifest.json` | the run: per source `status`, `items`, `expected`, notes; BA per search part `expected` vs `received` | end of run | |
| `_COMPLETE` | empty marker | last, only after a full (not `--only`) run | later steps skip days without it |

Other files:

| File | Meaning |
|---|---|
| `runs.csv` | one row per run and source: `run_id, day, source, started_utc, finished_utc, status (ok/warn/error/skipped), items, expected, new_texts, pending_texts (BA ads still without text), errors, collector_version, note` |
| `state/<source>_text_ids.txt.gz` | ids whose ad text is saved; rewritten daily, cut to ads still listed |
| `hsj_history/hsj_ads.jsonl.gz` | one-time import: one HamburgStudentJobs ad per row with its latest attributes + `first_day`, `last_day`, `days_seen` (UTC commit dates of `docs/data/jobs.json`) |

Backed up nightly to the side-pi: everything except `landing/`, `bronze/`, `silver/`.

## Tables

### Bronze (M2) - `bronze/{list,text}/date=D/part-NNN.parquet`

One schema for all sources; columns a source does not have are empty.

| Column (list) | Type | Meaning |
|---|---|---|
| `source` | str | `ba`, `arbeitnow`, `ats` |
| `ad_id` | str | BA `referenznummer`, Arbeitnow `slug`, career pages `ats:slug:id` |
| `day` | date | UTC day the ad was listed |
| `title`, `company` | str | as published |
| `city`, `plz`, `region` | str | BA: first work place; others: free-text location in `city` |
| `lat`, `lon` | float | BA only, degrees |
| `posted` | date | first published (BA `datumErsteVeroeffentlichung`, Arbeitnow `created_at`, career pages: published/created date) |
| `field` | str | BA job field searched (one of the 33 office fields) |
| `occupation`, `occupations` | str, list[str] | BA main job name + all job names |
| `contract` | str | BA `vertragsdauer` (e.g. `UNBEFRISTET`) |
| `pay_kind`, `pay_fixed`, `pay_from`, `pay_to` | str, float | BA pay as stated: kind (e.g. `STUNDENLOHN` = per hour), EUR |
| `minijob`, `remote` | bool | BA marginal employment; Arbeitnow remote flag |
| `tags` | list[str] | Arbeitnow tags |
| `employer_hash` | str | BA employer id (hashed by BA) |
| `url` | str | empty for BA (rebuild: `https://www.arbeitsagentur.de/jobsuche/jobdetail/<ad_id>`) |
| `cv` | int | collector version |

Text table: `source`, `ad_id`, `day`, `text` (raw), `occupation_id` (BA BERUFENET id), `homeoffice`, `partner` (BA partner portal), `cv`.

### Silver (M2)

| File | One row = |
|---|---|
| `silver/ads_open/as_of=D.parquet` | one open ad after day D: all list columns (latest values) + `first_seen`, `last_seen` (dates, UTC), `days_seen` (complete days listed), `missed` (complete days missing in a row, 0-1), `reopened` (times the ad came back after closing), `dup_group` (hash of company + title; compare only within one file), `dup_rank` (1 = the ad that counts), `dup_count` (ads in the group) |
| `silver/ads_closed/month=YYYY-MM/D.parquet` | one **closing** found when day D was processed; `last_seen` = last day listed, `closed_detected` = D. An ad that came back stays here too: closed now = `ads_closed` minus `ads_open` |
| `silver/texts/date=D/part.parquet` | one cleaned ad text saved on day D (HTML/Markdown removed) + `text_chars` (characters) |
| `silver/hsj_ads.parquet` | HamburgStudentJobs history, one row per ad |
| `silver/skills/v<N>/date=D.parquet` | one ad text of day D: `source`, `ad_id`, `skills` (list of names, empty if none); `v<N>` = word-list version |
| `silver/_state.json` | last processed day, counts, current open file |

Note: on the first day (2026-12-18) every ad has `first_seen` = 2026-12-18; use `posted` for when an ad really appeared.

### Gold (M3) - aggregates only

`gold/skill_week/week=<Monday>.parquet` = jobs first seen in that week; `gold/skill_open.parquet` = jobs open on the newest day.

| Column | Type | Meaning |
|---|---|---|
| `week` / `as_of` | date | Monday of the week (UTC) / day of the open-jobs table |
| `days_covered` | int | collected days in that week (7 = full week; week table only) |
| `source` | str | `ba`, `arbeitnow`, `ats`; never add them up, the same job can be on several |
| `area_level`, `area` | str | `country` = Germany, or `city` (BA spelling, e.g. `Nürnberg, Mittelfranken`) |
| `skill_group`, `skill` | str | from `skills/wordlist.py`; pairs with 0 jobs have no row |
| `jobs_with_skill` | int, jobs | different jobs (company + title) whose text mentions the skill |
| `jobs_with_text` | int, jobs | different jobs with a saved text = the base of the share |
| `jobs_total` | int, jobs | all different jobs, with or without a saved text |
| `share_pct` | float, % | `jobs_with_skill` / `jobs_with_text` x 100 |
| `wordlist_version` | int | word list used |
