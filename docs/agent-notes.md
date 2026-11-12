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

---

## 12 Nov 2026: Streamlit search page (`app.py`) and first live check

**What we asked**
- Build the Streamlit page for the search step, plus: several comma-separated keywords (one search each, merged without duplicates), user-chosen number of pages (default 4), search by region without a keyword, and "verify" for calls whose only link is the BDNS fallback.
- Live check with 4 social keywords, Catalonia + national.

**What the agent did**
- `sources/bdns.py`: `parse_keywords`, multi-keyword `find_calls` with merge by call number, region-only search (needs the numeric region id; tested live: an empty keyword is accepted), `pages` default 4, progress callback, `verify_link` flag on each call. No keyword and no region gives a clear error.
- `app.py`: keyword box, region multiselect (Catalonia default, national always included), pages and months controls, progress bar, open calls sorted by deadline, separate "no end date: verify" list, "Why were calls removed?" counts, BDNS-fallback warning, offline sample mode for development.
- 7 new tests (29 total).

**What went wrong / findings**
- Live check ("discapacidad, inclusión social, infancia, mujeres", last 6 months, Catalonia + national, 4 pages): 544 candidates, 436 direct grants removed, 96 other region, 6 deadline passed. Only **2 open calls and 4 "verify"** remain: few, because most BDNS calls are direct grants.
- 4 pages is a cap of 200 per keyword: "discapacidad" has 265 hits and "mujeres" 287 in 6 months, so some calls are not read at that setting.
- Data quirk, not fixed: a Burgos city-council call is tagged "ES - ESPAÑA" in BDNS, so it passes the national-region filter. The AI ranking step must check region fit.
- A live run with 544 candidates takes about 3 minutes (one detail request per candidate).

**How we tested it**
- `pytest`: 29 pass (new tests use a faked search, no network).
- Streamlit `AppTest` on the offline sample: page runs, search returns results, no exceptions.
- Live run against the real BDNS API as above.
