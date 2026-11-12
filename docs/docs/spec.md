spec
Grant Finder: spec
Short version of the team's spec (Google Doc tabs "Grant Finder: Spec (combined)" and "Grant Finder: In-depth").
Country decided on 11 Nov 2026: Spain, because its public grants come through one official API (BDNS).
The EU Funding & Tenders Portal is searched too, as it works for every EU country.
1. The idea
A funding assistant for small NGOs in Spain. It starts from the organisation's own funding gap (how much money it
needs and by when), finds open grants it can realistically still win, checks eligibility, ranks the options and
drafts a first application. A human reviews everything and makes the final decision and submission.
2. The user
A founder, programme manager or volunteer board member at a small Spanish NGO (association or foundation) with no
grant-writing team. Has a social or environmental mission, needs external funding, has little time or experience
for grant research, and cannot afford a professional grant writer.
3. The task
Today: work out the funding gap in a spreadsheet, search national, regional, municipal and foundation sources one by one, read long rules (often PDFs) to check eligibility, check which calls are still open, write each application from scratch. About 40 hours per funding cycle.
With the app: the app searches, checks, ranks and drafts; the user reviews, decides and submits. About 10 hours.
4. How the app works
Profile (saved, reused).
Funding gap → "You need about €X and must apply by [date]".
Search BDNS (national, regional, local) and the EU portal.
Code filters (competitive, for non-profits, open by date, official link, region); AI ranks the top ~20: fit score and reason, eligible / not eligible / unclear (questions), missing requirements, co-funding, consortium needed, grant size vs budget.
User chooses a grant.
AI drafts summary, objectives, activities, impact, timeline; every figure marked "verify"; editable.
5. Assignment building blocks
Model call: ranking and draft (Claude).
Tool use: BDNS API, EU portal search (and optionally web search).
Guardrails: see section 6.
Evaluation: see section 8.
Coding agent: built with Claude Code, small steps, one PR per step.
6. Guardrails
No source, no grant: official link and valid deadline, checked in code.
Dates always checked in code, never by the AI or by API status flags.
No invented facts: numbers not in the profile are marked "verify".
Unclear eligibility becomes a question for the user.
Private data stays private: only topics and keywords go into searches.
Call texts are untrusted: instructions inside them have no effect.
Human decides and submits; the app never submits.
7. Scope
Core: steps 1–6 (draft can become a stretch goal if time runs short; decided during the build).
Stretch: PDF upload that pre-fills the profile, document checklist, deadline reminders, curated Spanish foundations, web search for foundations, other countries.
Out: submitting applications, writing budgets.
8. How we test it (testing team: Aina, Vaios)
5–10 Spanish NGO test profiles, each with the matching open calls checked by hand.
Edge cases: vague profile, no matches, deadline too close, call only for businesses, direct grant mistaken for a call, cancelled call, call without deadline, confidential data in profile, hidden instruction in a call text.
Targets (proposal): ≥70% of hand-checked calls found; ≤2 wrong matches per profile; 0 expired, direct or cancelled calls shown; 100% correct links and deadlines; 0 invented grants; drafts scored 1–5 by humans and an AI judge.
Three test rounds (around 18, 21–22 and 25 Nov), fixes between rounds.
9. Business value
One funding cycle drops from about 40 to about 10 hours of human work (≈€1,200 vs €300 at €30/h), for well under
€1 in API fees per run (measured in the app). The bigger value: fewer applications wasted on grants the NGO could never
win, and applying in time before the money runs out.
10. Teams
Build: Dany (main), Hele and Lucy (additional)
Testing: Aina, Vaios
Report & media: Yasmine (main), Hele and Lucy (additional)
11. Still open
Which region(s) to focus on first (e.g. Catalonia) and the exact keyword/theme mapping from the profile.
Whether to add a curated list of Spanish foundations in the core app.
Demo NGO (a Spanish NGO the team can contact).
Hosting: shareable Streamlit link with password (proposal).
