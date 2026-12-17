# Pi 5 files (drafts until M1)

- `skill-detector-collect.service` - one collector run, `MemoryMax=200M`
- `skill-detector-collect.timer` - daily 06:00 Europe/Berlin, catches up after downtime

Raw files land on the SSD: `/mnt/ssd/skilldetector/landing/date=YYYY-MM-DD/` (UTC date).
The PC copies them nightly; nothing from that folder ever goes into git.
