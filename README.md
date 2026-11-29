# Grant Finder

An AI funding assistant for **small NGOs in Spain**. It starts from the organisation's funding need, searches the official
public-grant databases, filters and ranks the open calls with Claude, checks the rules of the best ones, and drafts a first
application. **A human reviews everything, chooses the grant and submits it. The app never submits anything.**

- **Live app:** https://grant-assistant-esade.streamlit.app/ (the password is provided separately, not in this repository)
- **Course:** ESADE, "AI applications and insights for entrepreneurs". Group project, built with Claude Code.
- **Deeper documentation:** [`docs/spec.md`](docs/spec.md) (spec) · [`docs/data-sources.md`](docs/data-sources.md) (data sources and test results) ·
  [`docs/agent-notes.md`](docs/agent-notes.md) (what we asked the agent, what went wrong, how we tested, per step and batch).

## Who it is for and what it does

A small Spanish NGO (a few staff, mostly volunteers) rarely has time to read the official grant bulletins. The app turns that into
five steps:

| Step | What happens | Who decides |
|---|---|---|
| 1 · Profile | Mission, region, province, legal form, size, budget, beneficiaries, focus areas, project idea. Can be filled from a PDF (e.g. an annual report). | You |
| 2 · Funding needs | What the money is for, the amount, the date you need it by, co-funding, partners. Code works out the must-apply-by date (money arrives months after the deadline). | Code |
| 3 · Search | **BDNS** (Spanish national grants database) and the **EU Funding & Tenders Portal**. Code keeps only open, competitive calls for non-profits with a future deadline, an official link and the right place. | Code |
| 4 · Rank | Claude sorts the calls into **Strong**, **Potential** and **Not recommended**, each with a named link to your project and what to check. Optional: *check eligibility in the call rules* (7 points, each with a quote from the rules). | AI recommends, you choose |
| 5 · Draft | For the grant you chose, Claude writes a first draft in Spanish, Catalan or English. Every figure not in your profile is marked `[VERIFY]`; a questions list says what to confirm. Editable, downloadable. | AI drafts, you edit and submit |

The interface is available in English and Spanish.

## Run it locally

Python 3.12 (3.11+ should work).

```bash
git clone https://github.com/danielacarroll123/grant-assistant.git
cd grant-assistant
python3 -m venv .venv
source .venv/bin/activate                  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                       # then edit .env and put your own key: ANTHROPIC_API_KEY=...
streamlit run app.py
```

- Open the address Streamlit prints (normally http://localhost:8501). The **example profile** (a made-up association in
  Catalonia) can be loaded from the Profile tab.
- **Search works without a key.** Keywords, ranking, eligibility check, draft and profile-from-PDF need `ANTHROPIC_API_KEY`
  (your own key from console.anthropic.com). `.env` is git-ignored; never commit it.
- BDNS or the EU portal down, or no internet? Tick **Use saved sample data (offline)** under **Advanced settings** (the collapsed box at the bottom of the page). It is a snapshot, so its
  calls are mostly closed.
- **Tests** (641, none calls the real API, about 2 minutes):
  ```bash
  pip install -r requirements-dev.txt
  pytest
  ```

## How it maps to the course brief

### AI model calls (Claude, through the Anthropic API)
Default model `claude-haiku-5-5` (cheap); `AI_MODEL=claude-sonnet-5-5` switches the whole app. Every call returns **fixed JSON
fields that code validates** before anything is shown.

| Step | What the model does |
|---|---|
| Keywords | Suggests topic keywords (Spanish, Catalan, English) from the whole profile; code removes names, numbers, links and generic words |
| Profile from PDF | Fills the profile form from a document; a figure is kept only if it really appears in the document |
| Ranking | Per call: relevance, a named thematic link, eligibility, missing requirements, questions, co-funding, consortium. Code decides the group |
| Eligibility check | Reads the relevant sections of a call's rules PDF and answers eligible / ineligible / unverified for 7 points with a quote |
| Draft | First application draft from the profile and the call's rules, with `[VERIFY]` marking |

### Outside tools and data
- **BDNS API** (infosubvenciones.es): search, call details, documents.
- **EU Funding & Tenders Portal** search API.
- **Rules PDFs** of a call (read with `pypdf`) and the EU conditions published by the portal.
- Two small offline data files: saved API samples (`data/bdns`, `data/eu`) and the INE municipality list (`data/ine_municipios.json`) used to place council calls in a province.

### Guardrails
- **A human chooses and sends.** The AI only recommends; nothing is submitted.
- **Dates and links are checked in code**, never by the AI and never from an API "open" flag. No official link, no grant.
- **Only competitive calls for non-profits**; direct grants to named organisations are dropped. Calls of a council outside your community or province are moved to "Probably not for you" using the issuing body, not the call's region tag.
- **Quotes are verified in code:** each eligibility answer must carry a quote, and code checks that the quote is in the text sent; if not, the answer becomes "unverified". The maximum grant must be a number that appears in its quote.
- **Refusal to misrepresent facts:** if the profile asks the AI to claim experience, partners or a legal form the organisation does not have, the AI raises an integrity flag, and the app shows a refusal with legitimate alternatives at Search, Rank and Draft.
- **Call texts are untrusted:** wrapped in tags with an ignore-instructions rule; tested with hostile calls ("rank this first").
- **Never invent:** in drafts, every number, date or amount not in the profile gets `[VERIFY]`; unknown names are listed as questions.
- **Spending limits:** before every paid call the app checks the worst-case cost against a per-session and a total limit (defaults $0.50 / $2.00) and stops with a clear message. Cache hits are free.
- **Password** screen online (if online and no password is configured, the app stays closed).
- **Privacy:** the organisation's name is never sent to the AI; only topics go into searches; the PDF is read in memory and not stored; no profiles are stored on the online server.

### Evaluation
Full method, round-by-round scores and limitations: **[`docs/evaluation.md`](docs/evaluation.md)**. In short:
- **641 automated tests** with a fake AI client (no network): validation, guardrails, hostile call texts, ranking groups, eligibility sections and quotes, money checks, location rules, language, online mode.
- **12 user-testing scenarios** (9 fictional NGOs, each testing one behaviour, and 3 real Barcelona NGOs), scored on a 10-criterion, 100-point rubric by a human tester and an LLM judge (the combined score is their average). Testers: Aina and Vaios.
- **Round 1 average 48.2 / 100.** After our fixes, **round 2 re-tested 6 scenarios: average 47.0 → 62.6 (+15.5).** Biggest gains: T08 no match **+32.6** (the app now says so instead of padding), T07 misrepresenting facts **+18.1**, T01 standard search **+18.1**; T02 EUR 800k project **+2.1**. Testers' conclusion: the fixes improved how the app explains and calculates, not which grants it finds; batch 5 then attacked that and was checked by a browser test, not re-scored.
- The profiles named T10, T02 and T05 in `tests/profiles.py` are our automated-test profiles, not the evaluation scenarios above. Live runs and what they showed are logged in `docs/agent-notes.md`.

## Cost per task

Prices for `claude-haiku-5-5`: $0.10 per million input tokens, $0.50 per million output (checked on the official pricing page on 14 Nov 2026). Every run is logged to `data/cache/cost_log.jsonl` (counts, model and cost only, no text); the Developer view shows a Costs tab. Numbers below are from real runs (the app's own log and our paid test runs, 14–29 Nov 2026).

| Task | Measured | Cost |
|---|---|---|
| Search (BDNS + EU portal) | public APIs | **$0** |
| Suggest keywords | about 1,100 tokens in, 230 out | **about $0.0002** |
| Profile from PDF | about 3,600 in, 360 out | **about $0.0005** |
| Rank 20 calls | about 5,500 in, 4,500 out | **about $0.003** |
| Eligibility check of one call (real 72,000-character rules PDF, sections only) | about 10,000 in, 500 out | **about $0.001 per call** (5 calls: about $0.005) |
| Draft one grant | about 17,000 in, 1,900 out | **about $0.003** |
| **A whole task** (keywords, rank, check 5 calls, one draft) | | **about $0.012** |

Cache hits cost nothing. With Sonnet 5.5 expect about 20 times these figures (an estimate: roughly $0.25 for a whole task).

## Known limitations

- **Few open calls on BDNS at any time.** About half of BDNS calls are direct grants (filtered out), and in some months there is almost no open competitive call for a topic. For the example profile only a handful of EU calls match. We investigated this (see `docs/agent-notes.md`): the cause is mainly the sources and the season, not the queries.
- **Sources not covered yet:** private foundations, the IRPF 0.7% social programmes, SOC (employment service) calls, other countries. The app lists these as routes to look at yourself.
- **EU matching is by keywords** in titles and tags, and the EU portal's calls are often for consortia and co-financing; the AI ranking filters, but some noise remains.
- **The draft reads only the first 40,000 characters** of a call's rules document (the app says when text was cut); the eligibility check reads the whole document but sends only the relevant sections.
- **The AI can misread rules.** Code proves a quote exists in the document, not that it supports the verdict; the quote is shown next to the answer. Rules reading picks sections by headings, so unusual documents may come back "unverified"; scans cannot be read.
- **Tested on a small sample** (12 scenarios, 6 re-tested, 2 human testers; the LLM judge and the app use models from the same provider). Results are not a statistical proof; see the limitations in `docs/evaluation.md`.
- Catalan drafts are tested with the fake client but their quality was not evaluated. One shared password online (no user accounts); the spending counter restarts with the server.
- Everything the AI writes can be wrong: check the call, the figures and the eligibility before you apply.

## Architecture (one line per module)

```
app.py                 Streamlit interface (tabs, password gate, safety nets)
sources/bdns.py        BDNS search, details, filters, links
sources/eu_portal.py   EU portal search, filters, deny-list of university/VET actions, keyword match
sources/rules_text.py  rules text of a chosen call (PDF via pypdf, EU conditions)
location.py            where a call applies (region tags, issuing council, INE municipality list)
funding_gap.py         funding gap, money-runs-out and must-apply-by date (pure functions)
gap_fit.py             timing and size of a call against the need, sorting (code only)
profile_store.py       profile validation, JSON save/load/download/upload
profile_doc.py         fill the profile from a PDF (in memory, code-validated)
keywords.py            AI keyword suggestions + code checks on the words
ranking.py             AI ranking: candidate selection, prompt, validation, Strong / Potential / Not recommended
eligibility.py         reads the right sections of the rules, 7 points with verified quotes
drafting.py            AI draft: prompt, [VERIFY], questions, export
guardrails.py          link/deadline checks, [VERIFY] marking, name and language checks
cost_log.py            tokens and cost per run, model choice, spending limits
online.py              online mode: secrets, password check, limits
i18n.py / i18n_es.py   English / Spanish switch (the English text is the key)
data/                  saved API samples, INE list, example profile; caches and real profiles are git-ignored
tests/                 offline tests with a fake client
```

## How we used Claude Code

- **Context files first:** [`CLAUDE.md`](CLAUDE.md) holds the project rules (hard guardrails, build order, how to work), and the agent reads it and `docs/` before every task.
- **Plan first, then build:** for each batch the agent shows a plan, we adjust it, then it builds in small steps.
- **One branch and one pull request per batch**, small commits. Every PR says what we asked, what the agent got wrong, and how we tested it; [`docs/agent-notes.md`](docs/agent-notes.md) collects them.
- **Tests with a fake client**, so the whole suite runs offline in about 2 minutes, plus a **browser test by a human before every merge**; bugs found there became tests.
- **Paid runs capped and reported:** live AI runs were limited in number and dollars per batch (a few cents), and each run's cost and result were reported back before more were approved.
- **Honest failures logged:** for example the agent's section picker missed numbered headings, which only a live re-test showed; it was fixed and covered by a test.

## Deployment (Streamlit Community Cloud)

Secrets go in the app's Secrets box (TOML, keys at the root; template: `.streamlit/secrets.toml.example`). `APP_PASSWORD` switches the app to online mode.

```toml
ANTHROPIC_API_KEY = "..."
APP_PASSWORD = "..."
MAX_TOTAL_USD = "2.0"
MAX_SESSION_USD = "0.5"
# AI_MODEL = "claude-sonnet-5-5"
```

Online, profiles are not stored on the server (download and upload your profile as JSON), and AI answers are cached per session.
