# Pre-mortem (risk register)

*Imagine Skill Detector has failed. Why?* Every answer below became a check that is built in
before the failure can happen. Written 2026-12-17, before any code. New risks are added as they
are noticed; a milestone is done only when all its checks exist **and** were proven to fire once.

Status: ⬜ open · 🟢 built and proven

---

## Part 1 - lessons from earlier projects

| # | What happened before | Lesson | Check in Skill Detector | Status |
|---|---|---|---|---|
| L1 | Count Down: a "seen ids" state file grew to 1 million duplicate rows (142 MB) and the Pi ran out of memory (2026-11-17) | State files that keep growing are dangerous | Text index (`state/<source>_text_ids.txt.gz`) is rewritten daily and cut to ads still listed, so it cannot grow past the live ads; tested | 🟢 built 2026-12-18 |
| L2 | Pi 4 froze: systemd memory limits were silently ignored (kernel flag missing, 2026-11-17) | A limit you have not checked is not a limit | Every service has `MemoryMax`; once, prove that going over it kills the job. Pages are written to disk at once, not collected in RAM | 🟢 proven 2026-12-18: 40M test job OOM-killed on the Pi 5; collector peak 100 MB under 200M |
| L3 | AISStream connect time grew slowly; failures went from 3 % to 33 % of runs | Things get slow before they break | `runs.csv` logs seconds per run; health report warns when run time doubles vs the 7-day median | 🟢 built + tested 2026-12-22: the collector compares each source with the median of its last 7 runs; more than twice as long (and 2+ minutes longer) -> `warn` in `runs.csv`, which the health report shows |
| L4 | Postgres on Istanbul time shifted whole days; Pi on Berlin time, PC on UTC+3 | Time zones break silently | All timestamps UTC; folders by UTC date; a test checks it | 🟢 2026-12-22: ruff rule set `DTZ` (pre-commit + CI) rejects any date/time without a time zone; tests check the day folder and API dates at 23:30 UTC |
| L5 | Sky & Sea "Hamburg port boom" was a collector artefact | A change in how you collect makes fake trends | `collector_version` in every row; search changes logged in `docs/decisions.md` and marked on charts | 🟢 built (`_cv` in every row, `collector_version` in runs.csv + manifest); charts in M5 |
| L6 | Pipeline sweep 2026-10-22: runs said OK, data was wrong | Check the data, not the exit code | Daily shape check: ad count within ±30 % of yesterday, no empty files, required fields present | 🟢 2026-12-22: `process/checks.py` per source and day: rows present, >= 95 % of collected ads usable, within ±30 % of the day before (and 100+ ads), title/company/city/BA field/text filled. A hit -> exit 1 -> FAIL in the health report; a source with a broken list does not close ads. 5 real days: no hit |
| L7 | An old SD-card system could have run a second copy of all collectors | Never two collectors for one job | Lock file; collector installed on the Pi 5 only | 🟢 Pi 5 only (2026-12-18); systemd never starts a running oneshot unit twice, so no lock file needed |
| L8 | HTD `.git` leak (2026-11-14) | A public repo can leak | `.gitignore` + `scripts/guard_no_data.py` in pre-commit **and** CI + gitleaks + GitHub push protection | 🟢 (skeleton) |

---

## Part 2 - new risks per milestone

### M0 - API test
| # | Risk | Check | Status |
|---|---|---|---|
| R0.1 | API caps results per search -> ads silently missing | Compare the API's total count with ads received; if different, split searches (job category / state) | ✅ 2026-12-18: cap = 10,000/search; split by job field + 1 day; 3 fields total = received |
| R0.2 | Full ad text no longer available from the details endpoint | Test first in M0; if missing, decide another route before M1 | ✅ 2026-12-18: `v4/jobdetails` gives full text (40/40) |
| R0.3 | Local LLM too slow for the daily volume | Measure ads/day and seconds per ad in M0; LLM only on data/AI/IT + sample (decided) | ✅ 2026-12-18: ~18 s/ad on CPU -> sample ~50/day + 100 labelled ads |

### M1 - Collector
| # | Risk | Check | Status |
|---|---|---|---|
| R1.1 | Run breaks halfway -> day looks like many jobs closed | `_COMPLETE` marker written last; later steps skip days without it | 🟢 built + tested; half-written day folders are deleted on the next run |
| R1.2 | Full text fetched for every ad every day -> too many requests | Details only for ads not in yesterday's list | 🟢 built + tested: text only for ads not in the text index, newest first, max 12,000/day |
| R1.3 | HTTP 429 / format change | Back-off + retry; validate reply shape; stop the day with a clear error, never save junk | 🟢 built: 3 retries (5/20/60 s); source error -> exit 1, its text index kept; one broken career page does not stop the others |
| R1.4 | SSD fills up | Measure MB/day in the first 3 days; disk-free warning in the health report | 🟢 measured 2026-12-22: ~35 MB/day raw + ~40 MB/day bronze/silver, 147 GB free; health report warns on low disk space |
| R1.5 | Raw ads have only one copy (side-pi backup keeps only `gold/` + `runs.csv`, decided 2026-12-18) -> SSD failure loses all history | Accepted; gold survives; re-check when the side-pi gets a bigger card | 🟡 accepted |
| R1.6 | Pi 5 processing step pushes memory over the edge (Nov 2026 freezes) | `MemoryMax` + `POLARS_MAX_THREADS=2`; one day per run; prove `memory.peak` stays under the cap | 🟢 2026-12-18: 500M cap fired (OOM kill, nothing else hit); slimmed (direct reads, categories, hashed dup key); real peak 537 MB -> cap 800M |

### M2 - Cleaning
| # | Risk | Check | Status |
|---|---|---|---|
| R2.1 | Staffing agencies post the same job many times -> inflated counts | Flag agency ads; second dedupe on company + title + city | 🟡 built: `dup_group` (company + title, gender tags removed) + `dup_rank`/`dup_count`; 34,066 of 168,710 ads are in groups > 1 (2026-12-18). Decided 2026-12-22: the same job counts once for Germany and once in each city |
| R2.2 | One failed day makes ads look closed | Ad is "closed" only after 2 complete days missing | 🟢 built + tested (also: a failed source's ads are never counted as missing; incomplete days skipped). Proven on real days: 6,581 ads closed by 2026-12-22 |
| R2.3 | A closed ad is listed again and looks like a new one -> too many "new" ads, wrong `first_seen` | Look new ids up in the closings of the last 90 days; keep `first_seen`, count `reopened` | 🟢 2026-12-22: found on real data (84 of 6,581 closed ads were back); fixed, tested, history replayed |

### M3 - Word list
| # | Risk | Check | Status |
|---|---|---|---|
| R3.1 | False hits ("R", "Go", "Java" in "JavaScript", "SAP" inside words) | `tests/tricky_skills.txt` written **before** the code; test must pass | 🟢 2026-12-22: 35 cases pass; ~70 real snippets for 9 risky names read by hand, all correct |
| R3.2 | German/English variants of one skill | One mapping table: spelling -> skill name | 🟢 2026-12-22: `skills/wordlist.py` is the one table; `WORDLIST_VERSION` change -> all texts searched again |
| R3.3 | Arbeitnow and career pages also list jobs abroad (London, Paris, Singapore) -> counted as German demand | Keep only places BA lists with a 5-digit postcode, or ads that say Germany | 🟢 2026-12-22: tested. First version missed BA itself (~4 % of its ads are abroad, mostly Austria), found while drawing the label sample; BA ads now need a German state or 5-digit postcode |
| R3.4 | BA texts are still being fetched, newest ads first -> shares over all open jobs are tilted to new ads | `jobs_with_text` next to `jobs_total` in every row; no chart from `skill_open` until coverage is near 100 % | 🟡 2026-12-22: 50,598 of 142,208 open BA jobs have a text; new jobs ~96 % |
| R3.5 | A word in the ad is not always a requirement ("our AI products", "keeping statistics") | Say "ads that mention", not "require"; M4 measures precision | 🟡 |

### M4 - LLM
| # | Risk | Check | Status |
|---|---|---|---|
| R4.1 | LLM invents skills | Evidence check: skill kept only if supported by the ad text | ⬜ |
| R4.2 | Broken / non-JSON output | Validate against a fixed schema; retry once; log failures | ⬜ |
| R4.3 | Model update -> fake trend | Pin model + version; store it in every row | ⬜ |
| R4.4 | Hand labels reflect one person's judgement | Written labelling rules; re-label 20 ads a week later and measure agreement | 🟡 2026-12-22: rules in `docs/labelling_rules.md`; second round (same 20 ads) prepared, not done yet |

### M5 - Salaries + dashboard
| # | Risk | Check | Status |
|---|---|---|---|
| R5.1 | Entgeltatlas uses job codes (KldB), ads use titles -> join fails | Check the job-code field in M0 | 🟡 M0: ads have `hauptberufId` (BERUFENET), not KldB -> lookup table needed in M5 |
| R5.2 | Salary read as "per ad" | Dashboard says "median salary for this job type" | ⬜ |

### M6 - Publish
| # | Risk | Check | Status |
|---|---|---|---|
| R6.1 | Claims about "the German job market" | Wording always "ads on the BA job board" | ⬜ |
| R6.2 | Aggregates small enough to identify one employer/person | Publish only groups with >= 10 ads | ⬜ |
