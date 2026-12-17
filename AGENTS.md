# AGENTS.md - rules for AI coding agents

Read this before changing anything. The README is for people; this file is for agents.

## Commands

```bash
pip install -e ".[dev]"            # once, inside .venv
pytest -q                          # all tests - must pass before every commit
ruff check . && ruff format --check .
python scripts/guard_no_data.py --all   # same leak check that CI runs
pre-commit run --all-files         # all local hooks
```

## Never

- **Never commit data.** No `.json.gz`, `.parquet`, `.csv`, `.jsonl`, `.db`, `.xlsx`, nothing
  under `data/`. Raw job ads can contain personal names. Test fixtures must be small and
  invented (`tests/fixtures/`, max 50 KB each).
- Never commit `.env`, keys or tokens.
- Never skip hooks (`--no-verify`) or weaken `scripts/guard_no_data.py` to make a commit pass.
- Never change how the collector searches (search terms, splits, filters) without bumping
  `COLLECTOR_VERSION` in `src/skill_detector/__init__.py` and adding a line to
  `docs/decisions.md`. A silent change creates fake trends.
- Never run heavy work (joins over many days, LLM runs) on the Raspberry Pi. The Pi only
  collects; the PC processes.
- Never invent skills: the LLM skill finder keeps a skill only if it is supported by the ad text.

## Always

- Store and compare all timestamps in **UTC**. File folders are named by UTC date
  (`date=YYYY-MM-DD`). The Pi runs on Berlin time, the PC on UTC+3 - never rely on local time.
- Write files atomically (write `*.tmp`, then rename). A day folder counts only when its
  `_COMPLETE` marker exists.
- Check data shape, not just exit codes (row counts vs yesterday, empty files, missing fields).
- Every new risk you notice goes into `docs/premortem.md` with its check.
- Every number shown to users gets a unit and a subject ("412 ads in Hamburg", not "412").

## Layout

- `src/skill_detector/collector/` - Pi side: API calls, raw files, `runs.csv`
- `src/skill_detector/{bronze,silver,gold}/` - PC side, Polars + Parquet
- `src/skill_detector/skills/` - word-list finder (v1) and LLM finder (v2)
- `tests/` - pytest; `tests/tricky_skills.txt` lists matches that must / must not happen
- `pi/` - systemd unit drafts (memory limit is required on every service)

## Commits

Short imperative subject ("Add M1 collector retry"). One milestone = one git tag
(`v0.1-M1`, `v0.2-M2`, ...) after its checks in `docs/milestones.md` pass.
