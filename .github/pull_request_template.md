## What and why

<!-- One or two sentences. Which milestone? -->

## Checklist

- [ ] `pytest -q` passes
- [ ] No data, `.env` or keys in the diff (`python scripts/guard_no_data.py --all`)
- [ ] Collector search changed? -> `COLLECTOR_VERSION` bumped + line in `docs/decisions.md`
- [ ] New risk noticed? -> added to `docs/premortem.md`
- [ ] Milestone check from `docs/premortem.md` done (name it): ...
