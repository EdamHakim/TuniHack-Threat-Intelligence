<!-- Title: <type>(<scope>): <summary> (#<issue>), e.g. fix(settings): stop env overriding frozen values (#21) -->

## What and why

Closes #

<!-- One or two sentences: what changed and why. -->

## How it was checked

- [ ] `uv run ruff check . && uv run ruff format --check .`
- [ ] `uv run basedpyright`
- [ ] `uv run pytest`
- [ ] Ran it for real (command and result below), or not needed

## Rules (AGENTS.md)

- [ ] Stays inside the TI track: anticipates or prioritises threats from outside signals
- [ ] Point-in-time: every new feature or query only uses rows with `first_seen ≤ D`, with a leakage test
- [ ] Frozen decisions untouched (profiles, split, K = 20, label, metrics)
- [ ] New model, API, dataset or library added to `docs/DISCLOSURE.md` and the README table
- [ ] UI text in `en.json` and `fr.json`; facts show source and date
- [ ] `docs/FEATURES.md` status updated if a feature moved
- [ ] No secrets, exploit code, personal data, raw API pulls or DuckDB files committed

## Notes for the reviewer

<!-- Anything left out, follow-ups, or decisions to confirm. -->
