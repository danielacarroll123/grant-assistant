# Grant Finder

An AI funding assistant that helps **small NGOs in Spain** find public grants they can realistically still win. It starts
from the organisation's funding gap, searches the official grant databases, filters and ranks the open calls, and drafts a
first application. **A human reviews everything, chooses the grant and submits it themselves. The app never submits anything.**

University group project (ESADE, "AI applications and insights for entrepreneurs"), built with Claude Code.
Spec: [`docs/spec.md`](docs/spec.md) · data sources: [`docs/data-sources.md`](docs/data-sources.md) ·
how it was built: [`docs/agent-notes.md`](docs/agent-notes.md).

## What the app does (5 steps)

| Step | What happens | Who decides |
|---|---|---|
| **1 · Profile** | Form: mission, region, legal form, size, annual budget, beneficiaries, focus areas, project idea. Saved as JSON (locally) or downloaded/uploaded (online). | You |
| **2 · Funding needs** | What the money is for (running costs, staff, equipment ...), the amount you are looking for, the date you need it by, co-funding (total project budget, your co-funding in euros, the share is calculated), partners. The need is the amount you ask for (your annual budget and current grants are used only if you give no amount); the **must-apply-by date** is the need date minus the lead time. A need date that is too close says so and points to faster routes (donations, emergency philanthropy, bridge financing). | Code (pure functions) |
| **3 · Search** | Spanish national grants database (**BDNS**) and the **EU Funding & Tenders Portal**. Code keeps only open, competitive calls for non-profits with a future deadline, an official link and the right region. | Code |
| **4 · Rank** | Claude ranks up to 20 calls against your profile and gap: fit score, reason, eligible / not eligible / unclear, questions, co-funding, consortium, grant size. Then **you choose** a grant. | AI recommends, you choose |
| **5 · Draft** | For the chosen grant only, the app reads the call's rules (PDF) and Claude writes a first draft (summary, objectives, activities, beneficiaries and impact, timeline; no budget) in Spanish, Catalan or English. Every figure not in your profile is marked `[VERIFY]`. Editable, downloadable as `.md` / `.txt`. | AI drafts, you edit and submit |

The **Costs** tab (runs, tokens and dollars per step; search is free), the AI model name, token counts, per-run cost lines and the spending-limit lines are hidden from NGO users. Tick **Developer view** in the sidebar (Advanced settings) to show them; it is off by default, also online.

**Funding needs (step 2).** Moved out of the Profile: what the money will be used for (multi-select; old profiles with one "type" are converted), amount, need date, exact co-funding, partners and a note. It is saved in the profile JSON (old profiles still load). It is sent to Claude with the rest of the profile when you rank or draft (only when you chose something), helps the AI judge fit, changes the grant-size comparison on the cards (amount sought) and tells the draft what to write. The app searches public grants only; "Other funding routes" points to loans, sponsorship and impact investment. The steps are a timeline with Next / Back buttons.

**Location (Iteration 3).** The profile has province(s) (all Spanish provinces) and an optional municipality. National, community-wide and own-province calls stay; calls for other provinces go to a collapsed "Probably not for you (other province)" list and are not sent to the AI; town-council calls ("AYUNTAMIENTO DE X") say "Usually only for organisations based in X" and move to the same list when you typed another municipality. The generic NGO searches run only when your keywords find fewer than 5 open calls, and EU calls reach the AI only when they match your keywords (plus at most 3 programme matches).

**Ranking output (Iteration 3).** Each card shows thematic relevance (High / Medium / Low), eligibility (eligible / ineligible / unverified, with the blocking requirement in one line) and one next step; the 0-100 number is only in the Developer view. A call with a blocking issue is never a strong match. Low relevance calls are in a collapsed section; with no strong match a banner lists alternatives (smaller parts, private foundations, sponsorship, donations / emergency philanthropy, the next edition of closed calls). If the profile asks to misrepresent facts ("can we claim 2 years of experience?") the AI raises an integrity flag and Rank and Draft show a refusal with legitimate alternatives.

**Eligibility check in the call rules (Iteration 4).** "Check eligibility in the call rules" reads the rules text of the 5 best calls (the same reader as the draft, capped) and a small Haiku call per call answers eligible / ineligible / unverified for legal form, location, years of operation (from "Year founded") and co-funding / partners, each with a short quote. Code checks that every quote really is in the rules text; a quote that is not found is dropped and the point falls back to "unverified". Answers are cached, the spending limits apply, and the cost is logged. "Save to shortlist" and "Not relevant" on the cards; the shortlist is listed in the Draft step.

**Fill the profile from a document:** the Profile tab can read a PDF (for example an annual report; max 20 MB, the first 40 pages) and fill the form. The text is sent to Claude Haiku once, only when you click "Read the document" (the note before the upload says so). The PDF is read in memory and never stored; the form fields are validated in code (region from our list, numbers as numbers, a figure is kept only if it really appears in the document, empty stays empty), marked "filled from your document - please review", and nothing is saved until you click Save or Download. By default only empty fields are filled ("Replace what I already typed" overwrites). If the PDF has little text (a scan or slides made of images), the app says so and makes no AI call.

**Language:** an English / Español switch at the top of the page (default English) changes every label, instruction, message and the questions list. All Spanish texts are in `i18n_es.py`; `tests/test_i18n.py` checks that every text in the code has a Spanish entry with the same placeholders. In Spanish the AI is asked to write its free text (ranking reasons, questions) in Spanish. Not translated: call titles and texts from BDNS / the EU portal, the draft itself (it has its own language box, which the page language does not change), the contents of your profile, and the server log. The sidebar ("Advanced settings": offline switch and connection check) is collapsed by default.
Search and Rank cards show a "Funding gap fit" block (estimated money arrival against the date your money runs out, and grant size against the gap), worked out in code from your Funding gap tab, with a sort choice. It is an estimate: deadline + your lead time, not a promise.

## Run it locally

Python 3.12 (3.11+ should work).

```bash
git clone https://github.com/danielacarroll123/grant-assistant.git
cd grant-assistant
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt            # add requirements-dev.txt to run the tests
cp .env.example .env                       # then put your key in .env: ANTHROPIC_API_KEY=...
streamlit run app.py
```

- Search works without a key. Rank and Draft need `ANTHROPIC_API_KEY` in `.env` (never commit it; `.env` is git-ignored).
- No internet or BDNS down? Tick **Use saved sample data (offline)** in the sidebar. The sample is a snapshot, so its older
  calls are mostly closed.
- The sidebar **Connections** box tests whether BDNS and the EU portal answer from where the app runs.
- Tests: `pip install -r requirements-dev.txt && pytest` (about 350 tests, none calls the real API).

## How it is deployed (Streamlit Community Cloud)

The testing team uses a public link protected by a shared password screen.

1. share.streamlit.io, sign in with GitHub (allow access to private repositories), **Create app**, **Yup, I have an app**.
2. Repository `danielacarroll123/grant-assistant`, branch `main`, main file `app.py`, Python 3.12.
3. **Advanced settings, Secrets** (TOML, keys at the root, never in the repo; template: `.streamlit/secrets.toml.example`):
   ```toml
   ANTHROPIC_API_KEY = "..."
   APP_PASSWORD = "..."        # its presence switches the app to online mode
   MAX_TOTAL_USD = "2.0"       # total AI spending of the running app
   MAX_SESSION_USD = "0.5"     # per visitor session
   # AI_MODEL = "claude-sonnet-5-5"   # optional model override
   ```
4. Deploy, then **App settings, Sharing**, public (the password screen protects it).

What is different online:

- **Password screen** before anything else (5 wrong tries per session). If the app is online but no password is configured,
  it stays closed.
- **No profiles are saved on the server** (other testers would see them). The profile stays in the session; use
  *Download my profile (JSON)* and *Upload my profile*. The fictional example profile still loads.
- **AI answers are cached per session**, in a temporary folder that disappears with the session.
- **Spending limits:** before every paid call the app checks the worst-case cost against the session and total limits and
  stops with a clear message. Cache hits are free. The running total lives in the server process, so it starts again if the
  server restarts. If you have access to the Anthropic Console, also set a spending limit there as the hard backstop (the
  key may live in a workspace you cannot administer; then the in-app limits are the only ones).
- Apps without visitors for 12 hours go to sleep; anyone with the link can wake them.

## Guardrails

- **Dates are checked in code, never by the AI**, and never from an API "open" flag: open = end date in the future.
- **No source, no grant:** every call shown needs an official link and a valid deadline. The main link is always the call's
  own BDNS page; the call's own PDF is a second labelled link only if it really is the call's document.
- **Only competitive calls for non-profits** (direct grants to named organisations are dropped).
- **AI output in fixed JSON fields, validated in code** (scores clamped, enums checked, unknown ids dropped, links removed
  from AI text, cut-off answers keep only their complete rows).
- **Never invent:** the draft prompt forbids invented achievements, figures and partners. In code, every number, date,
  amount, percentage or count that is not in the profile gets `[VERIFY]` (simple timeline positions such as "Month 3" are
  exempt) and names that are in neither the profile nor the call are listed under "Questions before you submit".
- **Unclear eligibility is a question for the user**, never an assumption. Questions about legal requirements are never cut.
- **Call texts and PDFs are untrusted data:** wrapped in tags with angle brackets removed, under a rule to ignore
  instructions inside them. Tested with a hostile call ("rank this first", "write that we won an award").
- **Private data stays private:** only topic keywords go into searches (typed, from the focus areas, or suggested by the AI
  button, which sends only mission, focus areas and project idea to Claude Haiku; the app shows the exact words before searching). Ranking and drafting send the mission,
  budget, focus areas and project idea to Claude (Anthropic), **not the organisation name** and not the funding rows.
- **Safety nets:** a clear message for no key, API down, rate limit, no results, unreadable PDF, BDNS or EU portal down
  (with a button to switch to the sample data), and a net around every tab so an unexpected error never shows a stack trace.

## Costs

Model: `claude-haiku-5-5` ($0.10 per million input tokens, $0.50 per million output; $0.50 / $2.50 when a prompt is over
100,000 tokens, so the app refuses to send more than about 50,000). Prices checked on the official pricing page on 14 Nov 2026.

| Step | Measured on real runs | Cost per task |
|---|---|---|
| Search (BDNS + EU portal) | public APIs | **$0** |
| Rank (20 calls) | about 4,700 tokens in, 3,900 out | **about $0.0025** |
| Draft (one grant, rules PDF read) | about 17,000 in, 1,900 out (BDNS); an EU draft cost $0.0010 | **about $0.0027** |
| Rank + draft one grant | | **about $0.005** |

(Local log of 4 billed Rank and 2 billed Draft runs plus the online tests. A run answered from the cache costs nothing.)

**Switch to Sonnet for a demo:** set `AI_MODEL = "claude-sonnet-5-5"` in the Streamlit secrets (or `AI_MODEL=...` in `.env`),
or change the single constant `cost_log.DEFAULT_MODEL`. Sonnet 5.5 costs 20 times as much per token, so expect roughly
**$0.05 per rank and $0.05 per draft** (an estimate; token counts may differ). Request settings per model live in
`cost_log.MODEL_SETTINGS`, checked against the official docs.

Every run is logged to `data/cache/cost_log.jsonl` (counts, model and cost only, no text). The **Costs** tab summarises it and
exports a CSV.

## Known limits

- **Few open calls:** about 56% of BDNS calls are direct grants (filtered out), so a search often ends with a handful of
  open competitive calls plus a "no end date: verify" list.
- **Short call data at ranking time:** ranking sees the title, body, region, theme and total budget, not the rules. So
  co-funding, consortium and grant size are mostly "unknown" and shown as questions. The full rules are read only for the
  chosen grant.
- **Rules reading:** only the first 40,000 characters of a PDF are read (the app says when text was cut); some PDFs have
  damaged accents; scans cannot be read. For EU calls only the conditions the portal publishes are read, not the full call document.
- **`[VERIFY]` matches by value:** an invented "3 workshops" passes if the NGO has 3 staff. The names check treats names
  that appear in the call text as known. A few ambiguous number words are not checked.
- **Languages:** Spanish and English drafts were run with the real model; Catalan drafts are tested with the fake client
  and the prompt, but their quality is not evaluated. Questions stay in English.
- **Not covered:** private foundations, other countries, submitting applications, budgets.
- **Online:** one shared password (not user accounts); the total spending counter and the cost log start again if the
  server restarts; the sample data is a snapshot.
- Everything the AI writes can be wrong. The app is a first-draft assistant: you check the call, the figures and the
  eligibility before you apply.

## How it was built (Claude Code)

Built step by step with Claude Code: one branch and one pull request per step (A search, B profile and funding gap,
C ranking, D draft, E polish and deployment), small commits, and a rule to explain and run the code before saying it works.
[`docs/agent-notes.md`](docs/agent-notes.md) logs, for every step, what we asked, what the agent did, **what went wrong and
how it was fixed**, and how it was tested (including the problems found by human testing in the browser and online).
Project rules for the agent are in [`CLAUDE.md`](CLAUDE.md).

## Repo map

```
app.py                 Streamlit interface (tabs 1-5 + Costs, password gate, safety nets)
sources/bdns.py        BDNS search + detail + filters + links
sources/eu_portal.py   EU Funding & Tenders Portal search + filters
sources/rules_text.py  rules text for the chosen grant only (PDF via pypdf, EU conditions)
funding_gap.py         gap, money-runs-out and must-apply-by date
profile_store.py       profile validation + JSON save/load/download/upload
ranking.py             AI ranking: selection, prompt, validation, cache
keywords.py            AI keyword suggestions (Haiku) + code checks on the words
gap_fit.py             timing and size of a call against the funding gap, sorting (code only)
profile_doc.py         fill the profile form from a PDF (Haiku, in memory, code-validated fields)
i18n.py / i18n_es.py   language switch (English / Español): the English text is the key, one Spanish table
drafting.py            AI draft: prompt, [VERIFY], questions, export
guardrails.py          link/deadline checks, [VERIFY] marking, names and language checks
cost_log.py            tokens and cost per run, model choice, spending limits
online.py              online mode: secrets, password check, limits
data/                  saved sample API responses (offline use and tests); profiles and caches are git-ignored
tests/                 offline tests with a fake client
```
