# Pi 5 files

`skill-detector-collect.*` installed 2026-12-18 (M1), `skill-detector-process.*` installed 2026-12-18 (M2).
Code on the Pi: `~/skill-detector` (copied with `git archive`; `DEPLOYED_COMMIT` names the commit).

The Pi 5 runs every daily step, so the pipeline runs without the PC.

| Unit | When (Europe/Berlin) | Memory cap | What |
|---|---|---|---|
| `skill-detector-collect.service` / `.timer` | 06:00 | 200M | Collector: API calls -> raw files (M1) |
| `skill-detector-process.service` / `.timer` | 07:00 | 800M | Bronze -> silver -> gold, word list, Postgres load (M2/M3) |

Busy slots to avoid on this Pi: 03:45 side-pi backup pull, 04:25 wel-ucdp, 06:31 apt.
Every unit has `MemoryMax` + `Nice`; after install, prove the cap is enforced
(`memory.peak` in the unit's cgroup is non-zero). No changes that need a reboot until the
owner is back after New Year.

Folders on the SSD (UTC dates):

```
/mnt/ssd/skilldetector/
  landing/date=YYYY-MM-DD/   raw JSON.gz per source, _COMPLETE last   (NOT backed up)
  bronze/  silver/           Parquet                                   (NOT backed up)
  gold/                      summary tables (skill x week x city ...)  (backed up)
  runs.csv                   one row per run and source                (backed up)
```

side-pi backup (`/usr/local/bin/side_backup.sh` on side-pi) must exclude `landing/`, `bronze/`
and `silver/` before the first collector run (M1). Accepted risk: raw ads exist only on the
Pi 5 SSD and cannot be fetched again.

The PC (LLM sample, M4) reads new ad texts from the Pi when it is on and copies its results
back to `gold/`. Nothing from these folders ever goes into git.
