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
| Adzuna summary calls (histogram / history) | **Not tested**: app id + key exist only as GitHub secrets of HamburgStudentJobs | open |
| HamburgStudentJobs history (`docs/data/jobs.json` git history) | 105 commits on 74 days, 2026-09-27 -> 2026-12-09 (local clone); 9,907 distinct ads, 3,419 with `skills` filled; board 711-4,423 ads; no ad text. Hamburg + student level only | 2026-12-18 |

## Tables

_Added per milestone (bronze in M1/M2, silver in M2, gold in M3+)._
