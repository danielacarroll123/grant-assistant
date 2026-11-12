# Agent notes (running log for the report)

One entry per step: what we asked, what the agent did, what went wrong and how it was fixed, how we tested it.
Rule: add an entry after every step and commit it.

---

## 12 Nov 2026: Setup and Step A (BDNS search)

**What we asked**
- Build `sources/bdns.py`: search, detail per call, code filters (see `docs/data-sources.md`).
- Move the project out of iCloud, check git, create branch `step-a-bdns-search`, run tests, commit and push.

**What the agent did**
- Wrote the BDNS module (search, detail with cache and pause, filters, link cleaning, region filter) and saved sample API responses in `data/bdns/` for offline work.
- Wrote offline tests in `tests/test_bdns.py` (22 tests on saved samples and hand-made edge cases).
- After the move: verified git, removed the duplicate `docs/docs/`, ran the tests, made four commits (setup, data, module, tests) and pushed the branch.

**What went wrong and how it was fixed**
- Docs were uploaded into `docs/docs/` by mistake. The agent noticed and moved them (the duplicate folder was removed; the copies in `docs/` were identical).
- One test only accepted `https://` links. The agent fixed the test, because `http://` official links are valid.
- Git hung because the repo was in an iCloud-synced folder (`~/Documents`). The agent could not solve it; we moved the project to `~/Projects` with a fresh clone.

**Sample data findings** (these shaped the filters)
- 86 of 100 calls were direct grants (not competitive), so they are filtered out.
- 51 had no end date, so they are shown separately as "verify".
- The `abierto` flag was unreliable, so "open" is decided in code from `fechaFinSolicitud`.
- 3 cancelled calls were found by searching "ANULADA", so cancelled calls are dropped.

**How we tested it**
- `pytest`: 22 offline tests pass (filters, dates, link cleaning, regions, end-to-end on saved samples, API error handling).
