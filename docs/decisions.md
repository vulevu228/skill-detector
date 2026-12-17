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
