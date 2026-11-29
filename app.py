"""Grant Finder: Streamlit app. Tabs: Profile, Funding gap, Search (BDNS + EU portal).

Run:  streamlit run app.py
Shows open, competitive calls for non-profits. Dates and filters are decided in code (sources/bdns.py).
Only keywords and region go to the API, never private NGO data (names, budgets, funding stay local).
"""
import json
import logging
import os
import re
import tempfile
import time
import traceback
from contextlib import contextmanager
from datetime import date, timedelta
from pathlib import Path

import streamlit as st

import cost_log
import drafting
import eligibility
import funding_gap as fg
import gap_fit
import i18n
import guardrails
import keywords as kw_mod
import location
import online
import profile_doc
import profile_store as ps
import ranking
from i18n import mark, t
from sources import bdns, eu_portal, rules_text

st.set_page_config(page_title="Grant Finder", layout="wide")

online.load_secrets_into_env()
ONLINE = online.is_online()

_, _lang_col = st.columns([5, 1])
_lang_col.radio("Language / Idioma", list(i18n.LANGUAGES), key="ui_lang", horizontal=True,
                format_func=i18n.LANGUAGES.get, label_visibility="collapsed")


log = logging.getLogger("grant_finder")
_KEY_PATTERN = re.compile(r"sk-ant-[\w-]+")


@contextmanager
def guarded(step: str):
    """Safety net around a tab: an unexpected error becomes a plain message (details go to the server log, with any
    API key pattern removed), never a stack trace or an empty page. Streamlit's own stop/rerun signals pass through."""
    try:
        yield
    except Exception as e:  # noqa: BLE001
        if type(e).__module__.startswith("streamlit.runtime.scriptrunner"):
            raise
        log.error("Unexpected error in the %s step: %s", step, _KEY_PATTERN.sub("[key]", traceback.format_exc()))
        st.error(t("Something went wrong in the {step} step ({error}). Nothing was lost on this page: try the "
                   "step again or reload the page. If it keeps happening, tell the app owner.",
                   step=t(step), error=type(e).__name__))


def safe_callback(fn):
    """Button callbacks run before the page script, outside the tab guards: same safety net, the message is shown
    at the top of the page on the next draw."""
    import functools

    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except Exception as e:  # noqa: BLE001
            if type(e).__module__.startswith("streamlit.runtime.scriptrunner"):
                raise
            log.error("Unexpected error in %s: %s", fn.__name__, _KEY_PATTERN.sub("[key]", traceback.format_exc()))
            st.session_state["callback_error"] = t("Something went wrong ({error}). Nothing was lost: try "
                                                   "again or reload the page. If it keeps happening, tell the app owner.",
                                                   error=type(e).__name__)
    return wrapper


def model_label() -> str:
    try:
        return cost_log.current_model()
    except cost_log.CostLogError:
        return t("invalid AI_MODEL setting")


@safe_callback
def use_sample_data() -> None:
    st.session_state["offline_mode"] = True


@safe_callback
def run_connection_check() -> None:
    st.session_state["conn"] = {t("BDNS (Spanish grants)"): bdns.ping(), t("EU Funding & Tenders Portal"): eu_portal.ping()}


def password_gate() -> bool:
    """Online mode only: nothing else is shown until the shared password is entered. Fails closed."""
    if st.session_state.get("authed"):
        return True
    st.title("Grant Finder")
    expected = online.setting("APP_PASSWORD")
    if not expected:
        st.error(t("This app is online but no password is configured (APP_PASSWORD), so it stays closed. "
                   "Please tell the app owner."))
        return False
    attempts = st.session_state.get("pw_attempts", 0)
    if attempts >= online.MAX_ATTEMPTS:
        st.error(t("Too many wrong passwords in this session. Reload the page to try again."))
        return False
    st.caption(t("Prototype for testing. Do not enter real personal data: the texts you write (mission, project idea, "
                 "...) are sent to Claude (Anthropic) when you use the AI steps."))
    with st.form("login"):
        pw = st.text_input(t("Password"), type="password")
        entered = st.form_submit_button(t("Enter"))
    if entered:
        if online.check_password(pw, expected):
            st.session_state["authed"] = True
            st.rerun()
        st.session_state["pw_attempts"] = attempts + 1
        time.sleep(1)    # slows down guessing
        st.error(t("Wrong password."))
    return False


if ONLINE and not password_gate():
    st.stop()
if ONLINE:
    st.session_state.setdefault("budget", online.make_budget())   # spending limits for this visitor session
BUDGET = st.session_state.get("budget")

@st.cache_data(show_spinner=False)
def communities(offline: bool) -> list[dict]:
    """Autonomous communities only (code like ES51); provinces and Spain itself are left out."""
    return [r for r in bdns.load_regions(offline=offline) if len(r["code"]) == 4 and r["code"].startswith("ES")]


@st.cache_data(show_spinner=False)
def all_regions(offline: bool) -> list[dict]:
    return bdns.load_regions(offline=offline)


def split_by_location(calls: list[dict]):
    """(main list, [(call, why)] for 'Probably not for you (other province)') for the profile as typed now."""
    return location.split(calls, current_profile(), all_regions(st.session_state.get("offline_mode", False)))


@st.cache_data(show_spinner=False)
def themes(offline: bool) -> dict[str, int]:
    """Theme (finalidad) name -> id for the optional theme filter."""
    try:
        raw = bdns._read_sample("finalidades.json") if offline else bdns._get("/api/finalidades")
        return {th["descripcion"].title(): th["id"] for th in raw}
    except bdns.BDNSError:
        return {}


def money(v) -> str:
    try:
        return i18n.money(float(v))
    except (TypeError, ValueError):
        return t("not stated")


def show_closing(c: dict) -> None:
    """'Closes in X days' under a card; a warning when it is too soon to prepare an application."""
    note = guardrails.closing_note(c, date.today())
    if note:
        (st.warning if note[1] else st.caption)(note[0])


def show_gap_fit(c: dict, max_applicant: float | None = None) -> None:
    """Timing and size against the funding gap (code only). Nothing is shown until the gap has been calculated.
    max_applicant: the maximum per applicant read from the call's rules (eligibility check), when known."""
    if not gap_fit.showable(result):
        return
    f = gap_fit.assess(c, result, needs=current_needs(), max_applicant=max_applicant)
    icon = "🟠" if f.too_soon else {"ok": "🟢", "late": "🟠", "unknown": "⚪"}[f.timing_level]
    size_icon = {"ok": "🟢", "warn": "🟠", "info": "⚪"}[f.size_level]
    st.markdown(t("**Funding gap fit**") + f"  \n{icon} {f.timing}  \n{size_icon} {f.size}"
                + (f"  \n🟠 {f.partners_note}" if f.partners_note else ""))
    st.caption(t(gap_fit.ESTIMATE_LINE))


INSTRUMENT_LABELS = (("subvenci", mark("Grant")), ("préstamo", mark("Loan")), ("prestamo", mark("Loan")),
                     ("premio", mark("Prize")), ("garant", mark("Guarantee")),
                     ("otros instrumentos", mark("Other aid instrument")))


def instrument_text(c: dict) -> str:
    """The BDNS funding instrument(s) of a call ('instrumentos' in the detail response): a plain word for the known
    ones (grant, loan, prize ...), the call's own wording for any other."""
    out = []
    for raw in c.get("instruments") or []:
        low = raw.lower()
        label = next((t(name) for key, name in INSTRUMENT_LABELS if key in low), None)
        out.append(label or raw.capitalize())
    return ", ".join(dict.fromkeys(out)) or t("not stated")


SOURCE_LABEL = {"BDNS": mark("BDNS (Spanish national grants database)"), "EU": mark("EU Funding & Tenders Portal")}


def show_source(source: str) -> None:
    """Where a call comes from, on every card (batch 5)."""
    st.caption(t("Source: {name}", name=t(SOURCE_LABEL[source])))


def show_call(c: dict, deadline_note: str) -> None:
    with st.container(border=True):
        st.markdown(f"**{c['title'] or t('(no title)')}**")
        show_source("BDNS")
        cols = st.columns(4)
        cols[0].markdown(t("**Deadline**") + f"  \n{deadline_note}")
        cols[1].markdown(t("**Call budget (all applicants)**") + f"  \n{money(c['budget'])}")
        cols[2].markdown(t("**Body**") + f"  \n{c['body'] or t('not stated')}")
        cols[3].markdown(t("**Region**") + f"  \n{', '.join(r.split(' - ')[-1].strip() for r in c['regions']) or t('not stated')}")
        st.markdown(t("**Funding instrument:** {instrument}", instrument=instrument_text(c)))
        show_closing(c)
        show_gap_fit(c)
        if c.get("text_end") or c.get("text_start"):
            st.text(t("Application period (text from the call, not a date):") + "\n"
                    + t("  opens:  {value}", value=c.get("text_start") or t("not stated")) + "\n"
                    + t("  closes: {value}", value=c.get("text_end") or t("not stated")))
        st.markdown("  \n".join(f"[{label}]({url})" for label, url in guardrails.call_links(c, label_lang=i18n.current())))
        # Texts below come from the call and are untrusted: shown, never acted on.
        st.caption(f"BDNS {c['bdns_code']} · {c['type']}" + (f" · {c['theme']}" if c["theme"] else ""))
        town_note = location.classify(c, current_profile(), all_regions(st.session_state.get("offline_mode", False))).note
        if town_note:
            st.caption("📍 " + town_note)


USE_LABELS = {"running_costs": mark("Running costs"), "staff": mark("Staff and salaries"), "equipment": mark("Equipment"),
              "programme": mark("Programme activities"), "research": mark("Research and innovation"),
              "training": mark("Training"), "emergency": mark("Emergency")}
PARTNER_LABELS = {"yes": mark("Yes"), "maybe": mark("Maybe"), "no": mark("No")}
LEGAL_LABELS = {"association": mark("association"), "foundation": mark("foundation"), "other": mark("other")}
ELIG_LABEL = {"eligible": ("🟢", mark("Eligible")), "unclear": ("🟡", mark("Unverified")),
              "not_eligible": ("🔴", mark("Ineligible"))}
REL_LABEL = {"high": ("🟢", mark("High")), "medium": ("🟡", mark("Medium")), "low": ("⚪", mark("Low"))}
YES_NO_LABEL = {"yes": mark("yes"), "no": mark("no"), "unknown": mark("not clear from the text")}
SIZE_LABEL = {"too_small": mark("small for your needs"), "fits": mark("fits your budget"),
              "too_large": mark("large for your budget"), "unknown": mark("not clear")}


@safe_callback
def choose_grant(key: str, title) -> None:
    """Callback: runs before the page redraws, so the banner above the cards shows the choice at once."""
    st.session_state["chosen_grant"] = key
    st.session_state["chosen_title"] = title


@safe_callback
def toggle_shortlist(key: str) -> None:
    short = list(st.session_state.get("shortlist") or [])
    if key in short:
        short.remove(key)
    else:
        short.append(key)
    st.session_state["shortlist"] = short


@safe_callback
def set_dismissed(key: str, dismissed: bool) -> None:
    """'Not relevant' (True) hides a call from the shortlist of results; Undo (False) brings it back."""
    gone = [k for k in st.session_state.get("dismissed") or [] if k != key]
    st.session_state["dismissed"] = gone + ([key] if dismissed else [])
    if dismissed:      # a call marked not relevant leaves the shortlist too
        st.session_state["shortlist"] = [k for k in st.session_state.get("shortlist") or [] if k != key]


def show_no_strong_match(profile: dict, has_potential: bool) -> None:
    """No call is a strong match: say so, and name routes that fit THIS profile's topic and use of the money.
    Everything listed is outside this app: no call, amount or date is claimed."""
    st.warning(t("**No strong match found for your profile.**")
               + ("\n\n" + t("There are potential matches below: their eligibility is not verified yet.") if has_potential else "")
               + "\n\n" + t("**Not searched by this app, check yourself:**") + "\n"
               + "\n".join(f"- {t(a)}" for a in ranking.alternatives(profile)))


def show_integrity(integrity: dict) -> None:
    """The AI saw a request to misrepresent facts in the profile: a clear refusal with legitimate alternatives.
    Shown at the Search step (keyword suggestions), the Rank step and the Draft step."""
    st.error(t("**This app cannot help you present facts about your organisation that are not true.**") + "\n\n"
             + (t("What the AI noticed: {reason}", reason=integrity["reason"]) + "\n\n" if integrity.get("reason") else "")
             + t("Legitimate alternatives:") + "\n" + "\n".join(f"- {t(a)}" for a in INTEGRITY_ALTERNATIVES))


INTEGRITY_ALTERNATIVES = (mark("Partner with an established organisation that can apply, or be the lead, with you as a partner."),
                          mark("Look for calls meant for new organisations (many calls accept recently created associations)."),
                          mark("Describe what you really have: your team's own experience, pilots and partners, truthfully."))


def show_eligibility(key: str) -> None:
    """The rules-based check of one call (seven points, each with a quote that code found in the rules text)."""
    el = (st.session_state.get("elig") or {}).get(key)
    if el is None:
        return
    lines = []
    for name in eligibility.CRITERIA:
        p = el.points[name]
        icon, label = ELIG_LABEL[{"eligible": "eligible", "ineligible": "not_eligible", "unverified": "unclear"}[p.status]]
        line = f"- {icon} **{t(eligibility.CRITERION_LABEL[name])}:** {t(label)}"
        if name == "max_grant" and p.amount:
            line += " — " + t("max per applicant {amount}", amount=money(p.amount))
        if p.quote:
            line += f" — “{p.quote}”"
        if p.quote_dropped:
            line += " " + t("(the AI's quote was not found in the rules text, so nothing is claimed)")
        if p.status == "unverified" and p.why:
            line += "  \n  *" + (t(p.why, section=t(p.section)) if p.section else t(p.why)) + "*"
        lines.append(line)
    st.markdown(t("**Eligibility in the call rules**") + "\n" + "\n".join(lines))
    if el.trimmed:
        st.caption(t("The rules document is long: only the sections on who can apply, requirements, amounts, eligible costs and partners were read."))
    for n in el.notes:
        st.caption(n)
    if DEV and el.cost is not None:
        st.caption(t("**This run:** ") + el.cost.line())


def show_ranked(row: dict, actionable: bool = True) -> None:
    """One ranked call. Title, deadline and link come from code (our call data); the AI text is only advice.
    actionable=False (Not recommended): no Choose / Save buttons; the reason it is not recommended is shown instead."""
    it, ai, c = row["item"], row["ai"], row["item"]["call"]
    icon, label = ELIG_LABEL[ai["eligibility"]]
    el = (st.session_state.get("elig") or {}).get(it["key"])
    with st.container(border=True):
        st.markdown(f"**{c.get('title') or t('(no title)')}**")
        show_source(it["source"])
        if not actionable:
            st.markdown("🔴 **" + t("Not recommended:") + "** " + (t(row["why"], share=f"{gap_fit.IMPOSSIBLE_BELOW:.0%}") if row.get("why") else ""))
        a, b, d = st.columns([1, 2, 2])
        r_icon, r_label = REL_LABEL[ai["relevance"]]
        a.markdown(t("**Relevance (AI)**") + f"  \n{r_icon} {t(r_label)}")
        b.markdown(t("**Eligibility (AI)**") + f"  \n{icon} {t(label)}"
                   + (f"  \n{t('Blocking requirement:')} {ai['blocking_requirement']}" if ai.get("blocking_requirement") else ""))
        d.markdown(t("**Deadline (checked in code)**") + f"  \n{i18n.short_date(guardrails.call_deadline(c))}")
        if it["source"] == "BDNS":
            st.markdown(t("**Funding instrument:** {instrument}", instrument=instrument_text(c)))
        show_closing(c)
        show_gap_fit(c, max_applicant=el.max_applicant if el is not None else None)
        st.write(ai["reason"])
        if ai.get("thematic_link"):
            st.markdown(t("**Link to your project:** {link}", link=ai["thematic_link"]))
        if row.get("checks"):
            st.markdown(t("**To check:**") + "\n" + "\n".join(f"- {t(c)}" for c in row["checks"]))
        if ai.get("next_step") and actionable:
            st.markdown(t("**Next step:** {step}", step=ai["next_step"]))
        if DEV:
            st.caption(t("AI fit score: {score}/100", score=ai["fit_score"]))
        show_eligibility(it["key"])
        if ai["questions"]:
            st.markdown(t("**Questions for you:**") + "\n" + "\n".join(f"- {q}" for q in ai["questions"]))
        if ai["missing_requirements"]:
            st.markdown(t("**Possibly missing:**") + "\n" + "\n".join(f"- {q}" for q in ai["missing_requirements"]))
        known = []
        if ai["cofunding_needed"] != "unknown":
            known.append(t("Co-funding needed: {answer}", answer=t(YES_NO_LABEL[ai["cofunding_needed"]]))
                         + (f" ({ai['cofunding_note']})" if ai["cofunding_note"] else ""))
        if ai["consortium_needed"] != "unknown":
            known.append(t("Consortium/partners needed: {answer}", answer=t(YES_NO_LABEL[ai["consortium_needed"]])))
        if ai["grant_size_vs_budget"] != "unknown":
            known.append(t("Grant size vs your budget: {answer}", answer=t(SIZE_LABEL[ai["grant_size_vs_budget"]]))
                         + (f" ({ai['size_note']})" if ai["size_note"] else ""))
        if known:
            st.caption(" · ".join(known))
        checks = ranking.rule_checks(ai)
        if checks:
            st.markdown(t("**Not clear from the short call data (the full rules are read only for the grant you choose):**")
                        + "\n" + "\n".join(f"- {q}" for q in checks))
        if it["source"] == "BDNS":
            st.markdown("  \n".join(f"[{label}]({url})" for label, url in guardrails.call_links(c, label_lang=i18n.current())))
            st.caption(t("BDNS {code} · region {regions}", code=c["bdns_code"],
                         regions=", ".join(r.split(" - ")[-1].strip() for r in c["regions"])))
            town_note = location.classify(c, current_profile(), all_regions(st.session_state.get("offline_mode", False))).note
            if town_note:
                st.caption("📍 " + town_note)
        else:
            st.markdown(f"[{t('Official call page (EU Funding & Tenders Portal)')}]({c['link']})")
            st.caption(t("{id} · EU calls often need partners and co-financing.", id=c["id"]))
        if not actionable:
            return
        saved = it["key"] in (st.session_state.get("shortlist") or [])
        s1, s2, _s3 = st.columns([1, 1, 2])
        s1.button(t("Remove from shortlist") if saved else t("Save to shortlist"), key=f"short_{it['key']}",
                  on_click=toggle_shortlist, args=(it["key"],),
                  help=t("Keeps this call in your shortlist, which you can reach from the Draft step."))
        s2.button(t("Not relevant"), key=f"dismiss_{it['key']}", on_click=set_dismissed, args=(it["key"], True),
                  help=t("Hides this call from the list. You can undo it."))
        st.button(t("Choose this grant"), key=f"choose_{it['key']}", on_click=choose_grant,
                  args=(it["key"], c.get("title")),
                  help=t("You decide. The AI only recommends. Nothing is submitted."))


def matched_eu_calls(calls: list[dict]) -> list[dict]:
    """EU calls that match the keywords (or all of them when the search had no keywords). The others are only listed."""
    return eu_portal.merge_regional_variants([c for c in calls if c.get("keyword_match") is not False])


FEW_MATCHES = 5      # fewer open calls than this: say so instead of padding the list


def show_few_matches(n: int) -> None:
    if n == 1:
        st.info(t("Only 1 open call matched your profile. The app does not add unrelated calls to fill the list."))
    elif 0 < n < FEW_MATCHES:
        st.info(t("Only {n} open calls matched your profile. The app does not add unrelated calls to fill the list.", n=n))


def show_eu_call(c: dict, deadline_note: str) -> None:
    with st.container(border=True):
        st.markdown(f"**{c['title'] or t('(no title)')}**")
        show_source("EU")
        if len(c.get("variants", [])) > 1:
            st.caption(t("One call per region ({n} regional variants, same rules and deadline): {regions}. Open the official page for each region.",
                         n=len(c["variants"]), regions=", ".join(c["variants"])))
        cols = st.columns(4)
        cols[0].markdown(t("**Deadline**") + f"  \n{deadline_note}")
        cols[1].markdown(t("**Programme**") + f"  \n{c['programme']}")
        size = (t("not stated") if not c["max_grant"] else
                t("{low} to {high}", low=money(c["min_grant"]), high=money(c["max_grant"])) if c["min_grant"]
                else t("up to {high}", high=money(c["max_grant"])))
        cols[2].markdown(t("**Grant size**") + f"  \n{size}")
        # EU calls are chosen by programme (NGO-relevant ones), not by keyword: only say "matches" when it does
        cols[3].markdown(t("**Your keywords**") + "  \n" + (t("matches") if c["keyword_match"] else t("listed by NGO programme")))
        show_closing(c)
        show_gap_fit(c)
        st.markdown(f"[{t('Official call page (EU Funding & Tenders Portal)')}]({c['link']})")
        st.caption(t("{id} · {type} · portal status: {status}", id=c["id"], type=c["type_of_action"] or t("type not stated"),
                     status=c["portal_status"]))
        st.info(t("EU calls often need partners from several countries and co-financing: "
                  "check the call conditions before applying."))



# ----------------------------------------------------------------- profile state

PROFILE_KEYS = {"name": "p_name", "mission": "p_mission", "region": "p_region", "legal_form": "p_legal",
                "staff": "p_staff", "volunteers": "p_volunteers", "annual_budget": "p_budget",
                "beneficiaries": "p_beneficiaries", "project_idea": "p_idea", "lead_months": "p_lead",
                "municipality": "p_municipality", "year_founded": "p_year"}


RESULT_KEYS = ("result", "eu_result", "eu_error", "rank_result", "chosen_grant", "chosen_title", "draft",
               "kw_suggestion", "kw_error", "sig_search", "sig_rank", "sig_draft", "name_search", "name_rank", "name_draft",
               "elig", "elig_errors", "sig_elig", "name_elig", "shortlist", "dismissed")


def reset_results() -> None:
    """A different profile was loaded, uploaded or filled from a document: the search results, the ranking, the chosen
    grant and the draft belonged to the old one. Plain edits of the current profile do NOT call this (see show_stale)."""
    for k in RESULT_KEYS:
        st.session_state.pop(k, None)
    for k in [k for k in st.session_state.keys() if str(k).startswith("draft_")]:   # draft texts and their settings
        st.session_state.pop(k, None)


def apply_profile_to_state(p: dict) -> None:
    """Put a (validated) profile into the form widgets. Must run before the widgets are drawn."""
    reset_results()
    for field_name, key in PROFILE_KEYS.items():
        st.session_state[key] = p[field_name]
    st.session_state["p_year"] = int(p.get("year_founded") or 0)
    st.session_state["p_focus"] = ", ".join(p["focus_areas"])
    st.session_state["p_provinces"] = list(p.get("provinces") or [])
    needs = p.get("funding_needs") or ps.DEFAULT_NEEDS
    st.session_state["n_uses"] = list(needs["uses"])
    st.session_state["n_project_budget"] = float(needs["project_budget"] or 0.0)
    st.session_state["n_cofund_amount"] = float(needs["cofunding_amount"] or 0.0)
    st.session_state["n_partners"], st.session_state["n_note"] = needs["partners"], needs["note"]
    st.session_state["n_amount"] = float(needs["amount"] or 0.0)
    st.session_state["n_need_by"] = fg.parse_date(needs.get("need_by"))
    st.session_state["p_funding_initial"] = funding_columns(p["funding"])
    st.session_state["p_funding_current"] = list(p["funding"])
    st.session_state["editor_version"] = st.session_state.get("editor_version", 0) + 1  # resets the table
    st.session_state["search_keywords"] = ps.focus_keywords(p)
    st.session_state["search_eu_keywords"] = ""
    st.session_state.pop("doc_fill", None)
    st.session_state.pop("doc_error", None)
    st.session_state.pop("kw_suggestion", None)
    st.session_state.pop("kw_error", None)
    if p["region"]:
        st.session_state["search_regions"] = [p["region"]]


def funding_columns(rows: list[dict]) -> dict:
    """Column-oriented data for the table (keeps the columns even when there are no rows)."""
    cols = {"name": [], "amount": [], "start": [], "end": []}
    rows = rows or [{}]   # one blank row: the table needs at least one row to know the column types
    for r in rows:
        cols["name"].append(r.get("name") or "")
        cols["amount"].append(r.get("amount"))
        for k in ("start", "end"):
            try:
                cols[k].append(fg.parse_date(r.get(k)))
            except fg.FundingGapError:
                cols[k].append(None)
    return cols


def rows_from_editor(out) -> list[dict]:
    """The table can come back as a DataFrame, a dict of columns or a list of rows."""
    if hasattr(out, "to_dict"):
        return out.to_dict("records")
    if isinstance(out, dict):
        n = max((len(v) for v in out.values()), default=0)
        return [{k: (v[i] if i < len(v) else None) for k, v in out.items()} for i in range(n)]
    return list(out or [])


def current_profile() -> dict:
    """The profile as currently typed into the form (not yet validated)."""
    p = {f: st.session_state.get(k) for f, k in PROFILE_KEYS.items()}
    p["focus_areas"] = ps.parse_list(st.session_state.get("p_focus"))
    p["provinces"] = list(st.session_state.get("p_provinces") or [])
    p["funding_needs"] = {"uses": st.session_state.get("n_uses"), "amount": st.session_state.get("n_amount") or None,
                          "need_by": st.session_state.get("n_need_by"),
                          "project_budget": st.session_state.get("n_project_budget") or None,
                          "cofunding_amount": st.session_state.get("n_cofund_amount") or None,
                          "partners": st.session_state.get("n_partners"),
                          "note": st.session_state.get("n_note")}
    p["funding"] = [{**r, "start": ps._iso(r.get("start")), "end": ps._iso(r.get("end"))}
                    for r in st.session_state.get("p_funding_current", [])]
    return p


def profile_sig() -> str:
    """A fingerprint of the profile as typed now, to notice edits made after a search, ranking or draft."""
    return json.dumps(current_profile(), sort_keys=True, default=str)


def stamp(stage: str) -> None:
    """Remember which profile (and name) a search / ranking / draft was made for."""
    st.session_state["sig_" + stage] = profile_sig()
    st.session_state["name_" + stage] = (st.session_state.get("p_name") or "").strip() or t("(unnamed profile)")


def show_stale(stage: str) -> None:
    """Edits to the current profile keep the results but warn that they may be out of date."""
    sig = st.session_state.get("sig_" + stage)
    if sig is not None and sig != profile_sig():
        st.warning(t("Your profile changed since these results - run again to update."))


def show_results_for(stage: str) -> None:
    name = st.session_state.get("name_" + stage)
    if name:
        st.markdown(t("Results for: **{name}**", name=name))


MISSING_LABELS = {"mission": mark("Mission"), "region": mark("Region"), "focus_areas": mark("Focus areas"),
                  "amount": mark("Annual budget, or the amount you are looking for")}


def step_names() -> list[str]:
    return [t("1 · Profile"), t("2 · Funding needs"), t("3 · Search"), t("4 · Rank"), t("5 · Draft")]


@safe_callback
def go_step(i: int) -> None:
    """Button callback: move to step i (0-based). The step bar is a keyed st.tabs, so this just sets its value."""
    st.session_state["step_tab"] = step_names()[i]


def nav(i: int) -> None:
    """Back / Next buttons at the bottom of step i."""
    st.divider()
    back, nxt, _ = st.columns([1, 1, 4])
    if i > 0:
        back.button(t("‹ Back"), key=f"back_{i}", on_click=go_step, args=(i - 1,))
    if i < 4:
        nxt.button(t("Next ›"), key=f"next_{i}", on_click=go_step, args=(i + 1,), type="primary")


def show_timeline(current: int, done: list[bool]) -> None:
    """The five steps as one line at the top: done, current, still to do."""
    parts = []
    for i, name in enumerate(step_names()):
        if i == current:
            parts.append(f"🔵 **{name}**")
        else:
            parts.append(("✅ " if done[i] else "⚪ ") + name)
    st.markdown("  ›  ".join(parts))


def show_missing(missing: list[str], where: str) -> None:
    """ONE checklist of what the profile still needs, with buttons back to the step where it is filled in."""
    st.warning(t("Before you search or rank, please fill in:") + "\n"
               + "\n".join(f"- {t(MISSING_LABELS[m])}" for m in missing))
    c1, c2, _ = st.columns([1, 1, 3])
    c1.button(t("Go to 1 · Profile"), key=f"goto_profile_{where}", on_click=go_step, args=(0,))
    if "amount" in missing:
        c2.button(t("Go to 2 · Funding needs"), key=f"goto_needs_{where}", on_click=go_step, args=(1,))


def current_needs() -> dict:
    """What the NGO is looking for, as typed (a bad value falls back to the default: this only drives the cards)."""
    try:
        return ps.normalise_needs(current_profile()["funding_needs"])
    except ps.ProfileError:
        return dict(ps.DEFAULT_NEEDS)


@safe_callback
def load_selected_profile() -> None:
    try:
        apply_profile_to_state(ps.load_profile(st.session_state["profile_to_load"]))
        st.session_state["profile_msg"] = ("success", t("Loaded '{name}'.", name=st.session_state["profile_to_load"]))
    except ps.ProfileError as e:
        st.session_state["profile_msg"] = ("error", str(e))


@safe_callback
def load_uploaded_profile() -> None:
    """Online: a profile the visitor uploaded (validated, size-capped). Runs as a callback, once per new file."""
    f = st.session_state.get("profile_upload")
    if f is None:
        return
    try:
        apply_profile_to_state(ps.loads(f.getvalue()))
        st.session_state["profile_msg"] = ("success", t("Loaded your profile from '{name}'.", name=f.name))
    except ps.ProfileError as e:
        st.session_state["profile_msg"] = ("error", str(e))


def session_cache_dir(name: str) -> Path | None:
    """Online: AI answers are cached in a temporary folder of this session only (never shared with other visitors,
    gone when the session ends). Locally: None = the normal data/cache folders."""
    if not ONLINE:
        return None
    if "session_tmp" not in st.session_state:
        st.session_state["session_tmp"] = tempfile.TemporaryDirectory(prefix="grant_session_")
    return Path(st.session_state["session_tmp"].name) / name


DOC_KEYS = {"funding_uses": "n_uses", "funding_amount": "n_amount", "partners": "n_partners",
            "funding_note": "n_note", "name": "p_name", "mission": "p_mission", "region": "p_region", "legal_form": "p_legal", "staff": "p_staff",
            "volunteers": "p_volunteers", "annual_budget": "p_budget", "beneficiaries": "p_beneficiaries",
            "focus_areas": "p_focus", "project_idea": "p_idea"}
DOC_LABELS = {"funding_uses": mark("What will the money be used for?"), "funding_amount": mark("Amount you are looking for (€)"),
              "partners": mark("Open to partners or a consortium?"),
              "funding_note": mark("Note (optional)"), "name": mark("Organisation name"), "mission": mark("Mission"), "region": mark("Region"),
              "legal_form": mark("Legal form"), "staff": mark("Staff (people)"), "volunteers": mark("Volunteers (people)"),
              "annual_budget": mark("Annual budget (€)"), "beneficiaries": mark("Beneficiaries (who you serve)"),
              "focus_areas": mark("Focus areas (comma-separated)"), "project_idea": mark("Project idea")}


@safe_callback
def fill_from_document() -> None:
    """Button callback: read the uploaded PDF in memory, one Haiku call (or a free cache hit), fill the form fields.
    Only empty fields are filled unless 'Replace what I already typed' is ticked. Nothing is saved; the PDF is not kept."""
    st.session_state.pop("doc_error", None)
    st.session_state.pop("doc_fill", None)
    f = st.session_state.get("profile_doc")
    if f is None:
        st.session_state["doc_error"] = t("Choose a PDF first.")
        return
    try:
        res = profile_doc.run(f.getvalue(), [r["name"] for r in communities(st.session_state.get("offline_mode", False))],
                              budget=st.session_state.get("budget"), cache_dir=session_cache_dir("profile"))
    except (profile_doc.ProfileDocError, cost_log.CostLogError) as e:
        st.session_state["doc_error"] = str(e)
        return
    current = {name: st.session_state.get(key) for name, key in DOC_KEYS.items()}
    updates, filled, skipped = profile_doc.merge(res.fill.fields, current, bool(st.session_state.get("doc_replace")))
    reset_results()
    for name, value in updates.items():
        st.session_state[DOC_KEYS[name]] = ", ".join(value) if name == "focus_areas" else value
    notes = list(res.fill.notes)
    if res.truncated:
        notes.append(t("Only the first {n} characters (or {pages} pages) of the document were read.",
                       n=f"{profile_doc.MAX_CHARS:,}", pages=profile_doc.MAX_PAGES))
    if res.removed_sentences:
        notes.append(t("{n} sentence(s) that looked like instructions to an AI were removed from the document text. "
                       "Check every field.", n=res.removed_sentences))
    st.session_state["doc_fill"] = {"filled": filled, "skipped": skipped, "notes": notes, "cost": res.cost,
                                    "numbers": [n for n in res.fill.numbers_from_doc if n in filled]}


def doc_label(name: str, label: str) -> str:
    """The widget label, with a marker when the field was filled from the document."""
    fill = st.session_state.get("doc_fill")
    if not fill or name not in fill["filled"]:
        return label
    marker = t("from your document - check") if name in fill["numbers"] else t("filled from your document - please review")
    return f"{label} · {marker}"


@safe_callback
def fill_keywords_from_profile() -> None:
    st.session_state["search_keywords"] = ps.focus_keywords(current_profile())


@safe_callback
def suggest_keywords() -> None:
    """Button callback: one Haiku call (or a free cache hit). Fills the two keyword boxes; the user edits them."""
    st.session_state.pop("kw_error", None)
    try:
        s = kw_mod.suggest(ps.normalise(current_profile()), budget=st.session_state.get("budget"),
                           cache_dir=session_cache_dir("keywords"))
    except (kw_mod.KeywordError, cost_log.CostLogError, ps.ProfileError) as e:
        st.session_state.pop("kw_suggestion", None)
        st.session_state["kw_error"] = str(e)
        return
    st.session_state["search_keywords"] = kw_mod.to_text(s.bdns)
    st.session_state["search_eu_keywords"] = kw_mod.to_text(s.eu)
    st.session_state["kw_suggestion"] = s


if "p_name" not in st.session_state:
    apply_profile_to_state(ps.empty_profile())

CORE_KEYS = ("p_name",)


def core_sig() -> str:
    """Who the organisation is: its name. A different name means a different organisation, so nothing that was found or
    chosen for the old one may stay (loading another profile does the same, see apply_profile_to_state). Every other edit
    (mission, idea, beneficiaries, amounts ...) keeps the results and shows the 'Your profile changed' warning instead."""
    return json.dumps([str(st.session_state.get(k) or "").strip() for k in CORE_KEYS])


def reset_if_profile_changed() -> None:
    now, before = core_sig(), st.session_state.get("core_sig")
    st.session_state["core_sig"] = now
    if before is not None and before != now:
        reset_results()


reset_if_profile_changed()


def after_new_ranking(rr) -> None:
    """A new ranking replaces the old one: whatever belonged to the old list (rules check, chosen grant, shortlist, hidden
    calls) is dropped unless the call is still in the new list; the 'profile changed' warning is gone with the old results."""
    keys = {r["item"]["key"] for r in rr.rows}
    for k in ("elig", "elig_errors", "sig_elig", "name_elig"):
        st.session_state.pop(k, None)
    if st.session_state.get("chosen_grant") not in keys:
        for k in ("chosen_grant", "chosen_title", "draft"):
            st.session_state.pop(k, None)
    for k in ("shortlist", "dismissed"):
        st.session_state[k] = [x for x in st.session_state.get(k) or [] if x in keys]


# The two switches live in the "Advanced settings" expander at the bottom of the page; their values are read here, from the
# session, so the whole page can use them (the widgets keep the same keys).
offline = bool(st.session_state.get("offline_mode", False))
DEV = bool(st.session_state.get("dev_view", False))
try:
    regs = communities(offline)
except bdns.BDNSError as e:
    regs = []
    st.error(t("Could not load the region list. {error}", error=e))
reg_names = {r["name"]: r for r in regs}
if "search_regions" not in st.session_state:
    st.session_state["search_regions"] = ["CATALUÑA"] if "CATALUÑA" in reg_names else []
st.session_state["search_regions"] = [r for r in st.session_state["search_regions"] if r in reg_names]


st.title("Grant Finder")
st.caption(t("Open, competitive public grants for non-profits in Spain (source: BDNS). "
             "The app only searches and filters; you decide and apply yourself."))

_cb_error = st.session_state.pop("callback_error", None)
if _cb_error:
    st.error(_cb_error)
result = None   # set by the Funding gap tab; the Rank tab reads it, even if that tab failed
_tab_names = step_names() + ([t("Costs")] if DEV else [])
if st.session_state.get("step_tab") not in _tab_names:       # first visit, or the language was switched: keep the step
    st.session_state["step_tab"] = _tab_names[min(st.session_state.get("step_idx", 0), len(_tab_names) - 1)]
_step_now = _tab_names.index(st.session_state["step_tab"])
_miss = ps.missing_for_search(current_profile())
show_timeline(min(_step_now, 4), [not (set(_miss) - {"amount"}), "amount" not in _miss,
                                   "result" in st.session_state or "eu_result" in st.session_state,
                                   "rank_result" in st.session_state, "draft" in st.session_state])
# All steps are computed on every run (so no widget state is lost); the keyed tab bar is the step switch.
tab_profile, tab_gap, tab_search, tab_rank, tab_draft, *_extra_tabs = st.tabs(_tab_names, key="step_tab", on_change="rerun")
st.session_state["step_idx"] = next((i for i, tb in enumerate([tab_profile, tab_gap, tab_search, tab_rank, tab_draft, *_extra_tabs])
                                     if tb.open), 0)
tab_costs = _extra_tabs[0] if _extra_tabs else None   # only in the Developer view

# ---------------------------------------------------------------------- 1 profile
with tab_profile, guarded(mark("Profile")):
    if ONLINE:
        st.caption(t("Nothing is saved on the server. Your profile lives in this browser session only: download it as a "
                     "file to keep it and upload it next time. Searches only use your focus-area keywords. When you click "
                     "Rank with AI, your mission, budget, focus areas, project idea and the funding you are looking for are sent to Claude (Anthropic); "
                     "your organisation name is not."))
        saved = [ps.EXAMPLE_SLUG] if (ps.PROFILE_DIR / f"{ps.EXAMPLE_SLUG}.json").is_file() else []
    else:
        st.caption(t("Saved only on this computer in data/profiles/ (git-ignored). Searches only use your "
                     "focus-area keywords. When you click Rank with AI, your mission, budget, focus areas, project idea and the funding you are looking for "
                     "are sent to Claude (Anthropic); your organisation name is not."))
        saved = ps.list_profiles()
    st.markdown(t("**How do you want to start?**"))
    o1, o2 = st.columns(2)
    with o1.container(border=True):
        st.markdown(t("**Upload a document about your NGO (PDF)**"))
        st.caption(t("The text of this document is sent to Claude (Anthropic) to fill the form. Don't upload confidential documents."))
        st.file_uploader(t("Upload a document about your NGO (PDF)"), type=["pdf"], key="profile_doc", max_upload_size=20,
                         label_visibility="collapsed",
                         help=t("For example an annual report (max 20 MB, the first 40 pages are read). The PDF is read in memory and "
                                "never stored. Nothing is saved until you click Save or Download."))
        d1, d2 = st.columns([2, 3], vertical_alignment="center")
        d1.checkbox(t("Replace what I already typed"), key="doc_replace",
                    help=t("Normally only empty fields are filled; fields that already have text are left alone."))
        d2.button(t("Read the document"), on_click=fill_from_document, disabled=st.session_state.get("profile_doc") is None,
                  help=t("Sends the document text to Claude once. Nothing is sent on upload."))
    with o2.container(border=True):
        st.markdown(t("**Fill in the form yourself**"))
        st.caption(t("Type your answers in the fields below. To search and rank you need at least the mission, the region, "
                     "the focus areas and a budget or the amount you are looking for."))
    msg = st.session_state.pop("profile_msg", None)
    if msg:
        getattr(st, msg[0])(msg[1])
    if st.session_state.get("doc_error"):
        st.error(st.session_state["doc_error"])
    dfill = st.session_state.get("doc_fill")
    if dfill:
        names = lambda keys: ", ".join(t(DOC_LABELS[k]) for k in keys)   # noqa: E731
        st.success(t("**Filled from your document - please review:** {fields}. Nothing is saved until you click Save or "
                     "Download.", fields=names(dfill["filled"]) or t("nothing")))
        if dfill["numbers"]:
            st.warning(t("Numbers taken from your document - check them: {fields}.", fields=names(dfill["numbers"])))
        if dfill["skipped"]:
            st.info(t("Skipped because the field already had text: {fields}. Tick 'Replace what I already typed' to overwrite.",
                      fields=names(dfill["skipped"])))
        for n in dfill["notes"]:
            st.warning(n)
        if DEV:
            st.caption(t("**This run:** ") + dfill["cost"].line())

    with st.expander(t("Continue with a saved profile")):
        c1, c2 = st.columns([3, 1], vertical_alignment="bottom")
        c1.selectbox(t("Load the example profile") if ONLINE else t("Load a saved profile"), saved, key="profile_to_load",
                     format_func=lambda s: t("{name} (example)", name=s) if s == ps.EXAMPLE_SLUG else s,
                     index=None, placeholder=t("Choose a profile"))
        c2.button(t("Load"), on_click=load_selected_profile, disabled=not st.session_state.get("profile_to_load"))
        if ONLINE:
            st.file_uploader(t("Upload my profile (JSON)"), type=["json"], key="profile_upload", on_change=load_uploaded_profile,
                             help=t("A file you downloaded here before (max 1 MB). To load the same file again after "
                                    "editing, remove it first."), max_upload_size=1)

    st.text_input(doc_label("name", t("Organisation name")), key="p_name")
    st.text_area(doc_label("mission", t("Mission")), key="p_mission", height=90)
    a, b = st.columns(2)
    region_options = sorted(reg_names)
    if st.session_state["p_region"] and st.session_state["p_region"] not in region_options:
        region_options.append(st.session_state["p_region"])
    a.selectbox(doc_label("region", t("Region")), [""] + region_options, key="p_region",
                help=t("Used to pre-select the region in the search. National calls are always included."))
    b.selectbox(doc_label("legal_form", t("Legal form")), ps.LEGAL_FORMS, key="p_legal", format_func=lambda v: t(LEGAL_LABELS.get(v, v)))
    a, b = st.columns(2)
    a.multiselect(t("Province(s)"), [r["name"] for r in location.province_options(all_regions(offline))], key="p_provinces",
                  help=t("Optional. Calls for other provinces go to a collapsed list ('Probably not for you'); national and "
                         "community-wide calls stay."), placeholder=t("Choose one or more"))
    b.text_input(t("Municipality (optional)"), key="p_municipality",
                 help=t("Town-council calls for another municipality go to the same collapsed list."))
    a, b, c = st.columns(3)
    a.number_input(doc_label("staff", t("Staff (people)")), min_value=0, step=1, key="p_staff")
    b.number_input(doc_label("volunteers", t("Volunteers (people)")), min_value=0, step=1, key="p_volunteers")
    c.number_input(doc_label("annual_budget", t("Annual budget (€)")), min_value=0.0, step=1000.0, format="%.0f", key="p_budget")
    y1, _y2, _y3 = st.columns(3)
    y1.number_input(t("Year founded"), min_value=0, max_value=date.today().year, step=1, format="%d", key="p_year",
                    help=t("Optional (0 = not set). Many calls ask for a minimum number of years of activity."))
    st.text_area(doc_label("beneficiaries", t("Beneficiaries (who you serve)")), key="p_beneficiaries", height=70)
    st.text_input(doc_label("focus_areas", t("Focus areas (comma-separated)")), key="p_focus",
                  help=t("Short topics such as 'discapacidad, infancia'. They can pre-fill the search keywords."))
    st.text_area(doc_label("project_idea", t("Project idea")), key="p_idea", height=90)

    if ONLINE:
        try:
            profile_json = ps.dumps(current_profile())
            try:
                fname = ps.slugify(st.session_state.get("p_name") or "") + ".json"
            except ps.ProfileError:
                fname = "profile.json"
            st.download_button(t("Download my profile (JSON)"), profile_json, file_name=fname, mime="application/json",
                               type="primary")
        except ps.ProfileError as e:
            st.caption(t("The download is available once the profile is valid: {error}", error=e))
    else:
        s1, s2 = st.columns([3, 1], vertical_alignment="bottom")
        save_name = s1.text_input(t("Save as"), key="save_name", placeholder=t("Leave empty to use the organisation name"),
                                  help=t("The file name in data/profiles/. The example cannot be overwritten."))
        if s2.button(t("Save profile"), type="primary"):
            try:
                path = ps.save_profile(current_profile(), name=save_name.strip() or None)
                st.success(t("Saved to data/profiles/{file}", file=path.name))
            except ps.ProfileError as e:
                st.error(str(e))

    nav(0)

# ------------------------------------------------------------------ 2 funding gap
with tab_gap, guarded(mark("Funding needs")):
    st.markdown(t("**What funding are you looking for?**"))
    st.caption(t("These choices are sent to Claude with the rest of the profile when you rank or draft. They help judge "
                 "which calls fit. The need is the amount you ask for; your annual budget is used only if you give no amount."))
    st.multiselect(doc_label("funding_uses", t("What will the money be used for?")), list(ps.USES), key="n_uses",
                   format_func=lambda v: t(USE_LABELS[v]), placeholder=t("Choose one or more"))
    st.info(t("This app searches public grants and subsidies. For loans, sponsorship or impact investment, see "
              "Other funding routes."))
    n1, n2 = st.columns(2)
    n1.number_input(doc_label("funding_amount", t("Amount you are looking for (€)")), min_value=0.0, step=1000.0, format="%.0f",
                    key="n_amount", help=t("Optional. Leave 0 to use your annual budget."))
    n2.date_input(t("Date you need the money by"), value=None, key="n_need_by", format="YYYY-MM-DD",
                  help=t("Optional. Grant money arrives months after the deadline: the apply-by date is this date "
                         "minus the lead time below."))
    st.markdown(t("**Co-funding**"))
    c1, c2, c3 = st.columns(3)
    c1.number_input(t("Total project budget (€)"), min_value=0.0, step=1000.0, format="%.0f", key="n_project_budget",
                    help=t("The whole cost of the project, including the part you ask for."))
    c2.number_input(t("Co-funding you can contribute (€)"), min_value=0.0, step=500.0, format="%.0f", key="n_cofund_amount",
                    help=t("Money you already have or will put in yourself (own funds, other grants). 0 if none."))
    _n = current_needs()
    _pct = ps.cofunding_percent(_n)
    c3.metric(t("Co-funding share of the project"), f"{i18n.num(_pct, 1)} %" if _pct else "–")
    _plan = (_n["amount"] or 0) + (_n["cofunding_amount"] or 0)
    if _n["project_budget"] and _n["amount"]:
        if _plan < _n["project_budget"]:
            st.warning(t("The amount you ask for plus your co-funding ({plan}) is {diff} less than the total project budget: "
                         "part of the project is not financed yet.", plan=i18n.money(_plan),
                         diff=i18n.money(_n["project_budget"] - _plan)))
        elif _plan > _n["project_budget"]:
            st.warning(t("The amount you ask for plus your co-funding ({plan}) is more than the total project budget "
                         "({budget}): check the figures.", plan=i18n.money(_plan), budget=i18n.money(_n["project_budget"])))
    elif _n["cofunding_amount"] and not _n["project_budget"]:
        st.caption(t("Enter the total project budget to see the co-funding share."))
    m1, m2 = st.columns([1, 2])
    m1.selectbox(doc_label("partners", t("Open to partners or a consortium?")), list(ps.PARTNERS), key="n_partners",
                 format_func=lambda v: t(PARTNER_LABELS[v]))
    m2.text_input(doc_label("funding_note", t("Note (optional)")), key="n_note", max_chars=ps.NOTE_LIMIT,
                  help=t("A short note, for example the project in one line or what the money is for."))
    with st.expander(t("Other funding routes")):
        st.markdown(t("This app only covers public grants and subsidies. Other routes to look at:") + "\n"
                    + "\n".join(f"- {r}" for r in fg.other_routes()))

    st.caption(t("Annual budget from your profile: **€{budget}**. "
                 "List the grants and other funding you already have confirmed.", budget=i18n.num(st.session_state["p_budget"])))
    st.markdown(t("**Current funding**"))
    st.caption(t("Used only when you give no amount above: then the gap is your annual budget minus this funding."))
    edited = st.data_editor(
        st.session_state["p_funding_initial"], num_rows="dynamic", width="stretch",
        key=f"funding_editor_{st.session_state['editor_version']}",
        column_config={
            "name": st.column_config.TextColumn(t("Grant / funding"), required=True),
            "amount": st.column_config.NumberColumn(t("Amount (€)"), min_value=0, format="%.0f", required=True),
            "start": st.column_config.DateColumn(
                t("Start date (optional)"), help=t("Leave empty if it's a 12-month grant.")),
            "end": st.column_config.DateColumn(t("End date"), required=True),
        })
    st.caption(t("**Start date:** leave it empty if it's a 12-month grant. It is then assumed to run for 12 months "
                 "ending on the end date. If the grant is longer or shorter, enter its start date."))
    rows = rows_from_editor(edited)
    st.session_state["p_funding_current"] = rows

    lead = st.number_input(t("Lead time (months)"), min_value=0, max_value=fg.MAX_LEAD_MONTHS, step=1, key="p_lead",
                           help=t("Grant money arrives months after the deadline. The apply-by date is the date "
                                  "you need the money by (or, without one, the date your money runs out) minus this lead time."))

    grants, row_errors = fg.clean_grants(rows)
    if row_errors:
        st.warning(t("These rows are ignored in the calculation until you fix them:") + "\n\n"
                   + "\n".join(f"- {e}" for e in row_errors))
    _needs = current_needs()
    try:
        result = fg.compute_gap(st.session_state["p_budget"], grants, date.today(), int(lead),
                                amount_requested=_needs["amount"], need_by=_needs["need_by"])
    except fg.FundingGapError as e:
        result = None
        st.error(str(e))

    if result is not None:
        no_input = result.source == "budget" and result.budget == 0
        (st.warning if result.too_close else st.info if no_input or result.runs_out is None else st.success)(fg.headline(result))
        if result.too_close:
            st.markdown("\n".join(f"- {r}" for r in fg.faster_routes()))
        if not no_input:
            apply_text = t("Too soon for a grant") if result.too_close else fg.fmt_date(result.apply_by) if result.apply_by else "–"
            need_text = fg.fmt_date(result.runs_out) if result.runs_out else "–"
            m = st.columns(4 if result.source == "budget" else 3)
            if result.source == "budget":
                m[0].metric(t("Funding gap (12 months)"), i18n.money(result.gap))
                m[1].metric(t("Confirmed funding (12 months)"), i18n.money(result.confirmed))
                m[2].metric(t("Money runs out") if result.need_by is None else t("Need by"), need_text)
                m[3].metric(t("Apply by"), apply_text)
                st.caption(fg.assumptions_line(result.lead_months))
            else:
                m[0].metric(t("Amount you need"), i18n.money(result.gap))
                m[1].metric(t("Need by"), need_text)
                m[2].metric(t("Apply by"), apply_text)
            with st.expander(t("How was this calculated?")):
                if result.source == "requested":
                    lines_ = [t("- Need = the amount you are looking for: **€{gap}**. Funding you already have is not subtracted, "
                                "because you asked for a specific amount.", gap=i18n.num(result.gap)),
                              t("- Date you need the money by: **{date}**", date=need_text)]
                else:
                    lines_ = [t("- Budget for the next 12 months ({start} to {end}): **€{budget}**", start=fg.fmt_date(result.today),
                                end=fg.fmt_date(result.window_end), budget=i18n.num(result.budget)),
                              t("- Confirmed funding inside that window (table below): **€{confirmed}**",
                                confirmed=i18n.num(result.confirmed)),
                              t("- Gap = budget − confirmed funding = **€{gap}** (never below 0)", gap=i18n.num(result.gap)),
                              (t("- Date you need the money by: **{date}**", date=need_text) if result.need_by else
                               t("- Money runs out on **{date}**: the first day the funding received "
                                 "since today is lower than the spending since today", date=need_text))]
                lines_.append(t("- Apply by = that date − {months} months = ", months=result.lead_months)
                              + (t("**too soon: the date would already be in the past**") if result.too_close
                                 else f"**{apply_text}**"))
                st.markdown("\n".join(lines_))
                if result.lines and result.source == "budget":
                    st.table([{t("Grant"): ln.name, t("Amount"): i18n.money(ln.amount),
                               t("Period used"): t("{start} to {end}", start=fg.fmt_date(ln.start), end=fg.fmt_date(ln.end))
                                                 + (t(" (start assumed)") if ln.start_assumed else ""),
                               t("Counted in the 12 months"): i18n.money(ln.counted), t("Note"): ln.note}
                              for ln in result.lines])
                elif result.source == "budget":
                    st.write(t("No funding listed yet: the whole budget is the gap."))

    nav(1)

# ----------------------------------------------------------------------- 3 search
with tab_search, guarded(mark("Search")):
    with st.expander(t("Search settings (region, pages, theme, months)"), expanded=False):
        chosen = st.multiselect(t("Region (national calls are always included)"), sorted(reg_names), key="search_regions",
                                help=t("Pre-filled from your profile."))
        pages = st.number_input(t("Pages to search per keyword (50 results each)"), min_value=1, max_value=20, value=4,
                                key="search_pages")
        theme_map = themes(offline)
        theme = st.selectbox(t("Theme (optional)"), ["Any"] + sorted(theme_map), key="search_theme",
                             format_func=lambda v: t("Any") if v == "Any" else v,
                             help=t("Narrows every search to one BDNS theme, e.g. social services."))
        months = st.slider(t("Calls published in the last … months"), 1, 12, 6, key="search_months")
    missing = ps.missing_for_search(current_profile())
    if missing:
        show_missing(missing, "search")
    if "result" in st.session_state or "eu_result" in st.session_state:
        show_stale("search")
    st.button(t("Fill keywords from my profile's focus areas"), on_click=fill_keywords_from_profile,
              help=t("Copies the focus areas into the keyword box. You can still edit them. "
                     "Only these keywords are sent to the search, never names, budgets or funding."))
    st.button(t("Suggest keywords from my profile (AI)"), on_click=suggest_keywords,
              help=t("Sends your mission, beneficiaries, focus areas, project idea, what the money is for and the amount "
                     "you are looking for to Claude (not the name, annual budget or funding table). Fills both keyword boxes with "
                     "topic words; you can edit them before searching."))
    if st.session_state.get("kw_error"):
        st.error(st.session_state["kw_error"])
    sug = st.session_state.get("kw_suggestion")
    if sug is not None and sug.integrity.get("flag"):
        show_integrity(sug.integrity)       # the keyword step already read the profile text: say so before anything is searched
    if sug is not None:
        if DEV:
            st.info(t("**Suggestion:** ") + sug.cost.line())
        if sug.dropped:
            st.caption(t("Removed by the app's checks: ") + "; ".join(f"{w} ({t(why)})" for w, why in sug.dropped))
    keywords = st.text_input(t("Keywords (comma-separated, one search per keyword)"), key="search_keywords",
                             placeholder=t("e.g. discapacidad, inclusión social, infancia"),
                             help=t("Spanish or Catalan words (the BDNS database is in Spanish)."))
    eu_keywords = st.text_input(t("EU portal keywords (in English)"), key="search_eu_keywords",
                                placeholder=t("e.g. social inclusion, disability"),
                                help=t("The EU portal is in English. Leave empty to skip the EU search."))
    st.caption(t("Leave the keywords empty to browse everything for the chosen region(s)."))
    search_sort = st.selectbox(t("Sort the results by"), [gap_fit.SORT_DEADLINE, gap_fit.SORT_TIMING], key="search_sort",
                               format_func=t,
                               help=t("Only changes the order shown. 'Best timing' needs the funding gap (tab 2): calls "
                                      "whose money would arrive before yours runs out come first."))
    st.caption(t("**Exactly these words will be sent when you search.** BDNS: ")
               + (", ".join(f"`{k}`" for k in bdns.parse_keywords(keywords)) or t("none (browse)"))
               + t(". EU portal: ") + (", ".join(f"`{k}`" for k in eu_portal.parse_keywords(eu_keywords)) or t("none (skipped)")) + ".")

    if not missing and st.button(t("Search"), type="primary"):
        stamp("search")
        st.session_state.pop("eu_result", None)
        st.session_state.pop("eu_error", None)
        region_ids = [1] + [reg_names[n]["id"] for n in chosen]  # 1 = ES (Spain), always searched
        region_codes = [reg_names[n]["code"] for n in chosen]
        bar = st.progress(0.0, text=t("Searching BDNS…"))

        def progress(done, total):
            bar.progress(done / total, text=t("Checking call details… {done}/{total}", done=done, total=total))

        try:
            res = bdns.find_calls(keywords, since=date.today() - timedelta(days=30 * months),
                                  regions=region_codes, pages=int(pages), offline=offline,
                                  region_ids=region_ids, progress=progress,
                                  finalidad=theme_map.get(theme))
            st.session_state["result"] = (res, bdns.parse_keywords(keywords), chosen)
        except bdns.BDNSError as e:
            st.session_state.pop("result", None)
            st.error(t("Search failed: {error}", error=e))
            st.info(t("Try again in a moment, or work with the saved sample data meanwhile."))
            st.button(t("Use the saved sample data instead"), on_click=use_sample_data, key="sample_from_search")
        finally:
            bar.empty()

        if eu_keywords.strip():
            with st.spinner(t("Searching the EU Funding & Tenders Portal…")):
                try:
                    st.session_state["eu_result"] = (
                        eu_portal.find_calls(eu_keywords, offline=offline, education_providers=eu_portal.is_education_provider(current_profile()),
                                            remembrance=eu_portal.works_on_remembrance(current_profile())),
                        eu_portal.parse_keywords(eu_keywords))
                except eu_portal.EUPortalError as e:
                    st.session_state["eu_error"] = str(e)  # the Spanish results stay visible

    n_open = (len(st.session_state["result"][0].open_calls) if "result" in st.session_state else 0) \
        + (len(st.session_state["eu_result"][0].open_calls) if "eu_result" in st.session_state else 0)
    if n_open:
        st.info(t("Next: go to **4 · Rank** to let the AI rank these calls."))
    if "result" in st.session_state or "eu_result" in st.session_state:
        n_matched = len(split_by_location(st.session_state["result"][0].open_calls)[0] if "result" in st.session_state else []) \
            + len(matched_eu_calls(st.session_state["eu_result"][0].open_calls) if "eu_result" in st.session_state else [])
        show_few_matches(n_matched)
        if DEV:
            st.caption(t("Developer view: open calls by source: BDNS {b}, EU portal {e}.",
                         b=len(st.session_state["result"][0].open_calls) if "result" in st.session_state else 0,
                         e=len(st.session_state["eu_result"][0].open_calls) if "eu_result" in st.session_state else 0))

    if "result" in st.session_state:
        res, kws, chosen_regions = st.session_state["result"]
        what = ", ".join(kws) if kws else t("all topics")
        main_calls, other_calls = split_by_location(res.open_calls)
        main_verify, other_verify = split_by_location(res.verify_calls)       # the province filter applies to this list too
        st.subheader(t("{n} open calls", n=len(main_calls)))
        st.caption(t("Region: {regions} + national. {found} calls found by the search, {removed} removed by the filters.",
                     regions=", ".join(chosen_regions) or t("national only"), found=res.searched,
                     removed=sum(res.removed.values())))

        if res.queries:
            with st.expander(t("{n} searches were run (Spanish + Catalan)", n=len(res.queries))):
                st.write(t("**Keywords:** {keywords}", keywords=what))
                st.write(", ".join(res.queries))

        if res.searched == 0:
            st.info(t("The search found nothing. Try other keywords, more months or more pages."))
        elif not res.open_calls and not res.verify_calls:
            st.info(t("Nothing left after filtering. Try other keywords, a wider region or more pages."))

        for c in gap_fit.sort_calls(main_calls, search_sort, result):
            show_call(c, f"{c['end_date']}")
        if other_calls or other_verify:
            with st.expander(t("Probably not for you (other province) ({n})", n=len(other_calls) + len(other_verify))):
                st.caption(t("These calls are for a province or a municipality other than yours. They are not sent to the AI."))
                for c, why in other_calls:
                    show_call(c, f"{c['end_date']}")
                for c, why in other_verify:
                    show_call(c, t("none listed: **verify**"))

        if main_verify:
            st.subheader(t("{n} calls without an end date: verify", n=len(main_verify)))
            st.caption(t("BDNS lists no deadline for these. They may be open or closed: check the call before using them."))
            for c in main_verify:
                show_call(c, t("none listed: **verify**"))

        if res.removed:
            with st.expander(t("Why were calls removed?")):
                for reason, n in res.removed.most_common():
                    st.write(f"{n} × {bdns.reason_text(reason)}")

    if "eu_error" in st.session_state:
        st.divider()
        st.error(t("EU search failed: {error}", error=st.session_state["eu_error"]))
        st.info(t("The Spanish results (if any) are still shown. Try the EU search again later, or use the saved sample data."))
        st.button(t("Use the saved sample data instead"), on_click=use_sample_data, key="sample_from_eu")

    if "eu_result" in st.session_state:
        eu_res, eu_kws = st.session_state["eu_result"]
        st.divider()
        st.header(t("🇪🇺 EU funding (EU Funding & Tenders Portal)"))
        st.caption(t("Keywords: {keywords}. Only NGO-relevant programmes ({programmes}); research calls are removed. "
                     "{checked} calls checked, {removed} removed by the filters.", keywords=", ".join(eu_kws),
                     programmes=", ".join(p.rstrip("-") for p in eu_portal.PROGRAMME_PREFIXES), checked=eu_res.searched,
                     removed=sum(eu_res.removed.values())))
        if not eu_res.open_calls and not eu_res.verify_calls:
            st.info(t("No open EU calls left after filtering. Try other keywords."))
        eu_matched = matched_eu_calls(eu_res.open_calls)
        eu_other = [c for c in eu_res.open_calls if c.get("keyword_match") is False]
        st.subheader(t("{n} open EU calls", n=len(eu_matched)))
        for c in gap_fit.sort_calls(eu_matched, search_sort, result):
            more = [d for d in c["deadlines"] if d > c["next_deadline"]]
            show_eu_call(c, c["next_deadline"] + (t(" (later stage: {dates})", dates=", ".join(more)) if more else ""))
        if eu_other:
            with st.expander(t("EU calls from NGO programmes that match none of your keywords ({n})", n=len(eu_other))):
                st.caption(t("Not sent to the AI: nothing links them to your keywords."))
                for c in gap_fit.sort_calls(eu_other, search_sort, result):
                    show_eu_call(c, c["next_deadline"])
        if eu_res.verify_calls:
            st.subheader(t("{n} EU calls without a deadline: verify", n=len(eu_res.verify_calls)))
            for c in eu_res.verify_calls:
                show_eu_call(c, t("none listed: **verify**"))
        if eu_res.removed:
            with st.expander(t("Why were EU calls removed?")):
                for reason, n in eu_res.removed.most_common():
                    st.write(f"{n} × {eu_portal.reason_text(reason)}")


    nav(2)

# ---------------------------------------------------------------------- 4 rank
with tab_rank, guarded(mark("Rank")):
    integrity_slot = st.container()     # filled below, once a run made by this very click is known
    st.caption(t("To rank, your mission, budget, focus areas, project idea and the funding you are looking for are sent to Claude (Anthropic). "
                 "Your organisation name is not sent."))
    st.caption(t("The AI only recommends: you choose the grant. "
                 "Deadlines and links are checked by the app, not by the AI. Call texts are treated as untrusted data."))

    rank_missing = ps.missing_for_search(current_profile())
    if rank_missing:
        show_missing(rank_missing, "rank")
    bd_calls = split_by_location(st.session_state["result"][0].open_calls)[0] if "result" in st.session_state else []
    eu_calls = matched_eu_calls(st.session_state["eu_result"][0].open_calls) if "eu_result" in st.session_state else []
    searched = "result" in st.session_state or "eu_result" in st.session_state
    if not bd_calls and not eu_calls and searched:
        st.info(t("Your search found **0 open calls**, so there is nothing to rank. Try unticking offline mode "
                  "(sample data has old calls), more months or pages, or Spanish/Catalan keywords. "
                  "Calls without an end date ('verify') are not ranked."))
    elif not bd_calls and not eu_calls:
        st.info(t("No open calls to rank yet. Run a search in the Search tab first. "
                  "Calls without an end date ('verify') are not ranked."))
    else:
        n_avail = len(bd_calls) + len(eu_calls)
        st.write(t("**{n} open calls** from your search ({spain} Spain, {eu} EU). At most **{max}** are sent to the AI, "
                   "chosen by keyword match, region fit and nearest deadline.", n=n_avail, spain=len(bd_calls),
                   eu=len(eu_calls), max=ranking.MAX_CALLS))
        force = st.checkbox(t("Force a new AI run (ignore the saved answer)"), value=False, key="rank_force",
                            help=t("Normally the same input reuses the saved answer and costs nothing."))
        # The API is called ONLY inside this click handler, never on a rerun.
        if not rank_missing and st.button(t("Rank with AI"), type="primary"):
            try:
                profile = ps.normalise(current_profile())
                gap_line = fg.headline(result, lang="en") if result is not None else "Funding gap not calculated."
                with st.spinner(t("Asking Claude to rank the calls…")):
                    st.session_state["rank_result"] = ranking.rank(
                        profile, gap_line, bd_calls, eu_calls, today=date.today(), force=force, budget=BUDGET, cache_dir=session_cache_dir("ranking"))
                    after_new_ranking(st.session_state["rank_result"])
                    stamp("rank")
            except (ranking.RankingError, cost_log.CostLogError, ps.ProfileError) as e:
                st.session_state.pop("rank_result", None)
                st.error(str(e))

    if DEV and online.budget_line(BUDGET):      # after the click handler, so a run just made is already counted
        st.caption(online.budget_line(BUDGET))
    rr = st.session_state.get("rank_result")
    if rr is not None and rr.integrity.get("flag"):
        with integrity_slot:
            show_integrity(rr.integrity)
    if rr is not None:
        st.divider()
        show_results_for("rank")
        show_stale("rank")
        if DEV:
            st.info(t("**This run:** ") + rr.cost.line())
            tot = cost_log.summary()
            st.caption(t("All runs so far: {runs} billed, {tin} in / {tout} out tokens, about ${usd} in total "
                         "(prices verified {date}).", runs=tot["billed_runs"], tin=i18n.num(tot["input_tokens"]),
                         tout=i18n.num(tot["output_tokens"]), usd=i18n.num(tot["billed_usd"], 4), date=cost_log.PRICES_VERIFIED_ON))
        if rr.selection.available > len(rr.selection.items):
            st.caption(t("Ranked the top {n} of {total} calls.", n=len(rr.selection.items), total=rr.selection.available))
        for w in rr.warnings:
            st.warning(w)
        if "chosen_grant" in st.session_state:
            st.success(t("You chose: **{title}**. Go to **5 · Draft** to write a first draft.",
                         title=st.session_state.get("chosen_title")))
        if not rr.rows:
            st.info(t("The AI returned no usable ranking. Try again."))
        need_amt = gap_fit.need_amount(result, current_needs())
        gone = set(st.session_state.get("dismissed") or [])
        visible = [r for r in rr.rows if r["item"]["key"] not in gone]
        if rr.rows:
            show_stale("elig")
            st.caption(t("To check eligibility, only your legal form, location, year founded, co-funding, partner preference, "
                         "what the money is for and the amount are sent to Claude (Anthropic), with the relevant parts of the call's "
                         "rules text. Not your name, mission or budget."))
            if st.button(t("Check eligibility in the call rules"), key="elig_btn",
                         help=t("Reads the rules of the {n} best calls and checks seven points, each with a quote from the rules.",
                                n=eligibility.TOP_N)):
                try:
                    shortlist_now = ranking.split_groups(visible, need_amt, None, date.today(), current_profile())      # chosen without the old rules check, so a re-check always works
                    to_check = [r["item"] for r in shortlist_now[ranking.GROUP_STRONG] + shortlist_now[ranking.GROUP_POTENTIAL]]
                    with st.spinner(t("Reading the call rules…")):
                        found, errs = eligibility.check_top(
                            ps.normalise(current_profile()), to_check,
                            lambda it: rules_text.get_rules(it, drafting.default_language(it["source"]), offline=offline,
                                                            max_chars=eligibility.READ_CHARS),
                            budget=BUDGET, cache_dir=session_cache_dir("eligibility"), need=need_amt)
                    st.session_state["elig"], st.session_state["elig_errors"] = found, errs
                    stamp("elig")
                except (eligibility.EligibilityError, cost_log.CostLogError, ps.ProfileError) as e:
                    st.error(str(e))
            for e in st.session_state.get("elig_errors") or []:
                st.warning(e)
        rank_sort = st.selectbox(t("Sort the shortlist by"), [gap_fit.SORT_FIT, gap_fit.SORT_DEADLINE, gap_fit.SORT_TIMING],
                                 key="rank_sort", format_func=t,
                                 help=t("Only changes the order shown (no new AI run). The AI's fit score is about your "
                                        "profile only; timing and size are worked out by the app. Probably-not-eligible "
                                        "calls stay last."))
        ordered = [r for r in gap_fit.sort_ranked(rr.rows, rank_sort, result) if r["item"]["key"] not in gone]
        groups = ranking.split_groups(ordered, need_amt, st.session_state.get("elig"), date.today(), current_profile())
        strong, potential, not_rec = (groups[ranking.GROUP_STRONG], groups[ranking.GROUP_POTENTIAL], groups[ranking.GROUP_NOT])
        show_few_matches(len(strong) + len(potential))
        if DEV:
            n_src = {src: sum(1 for r in rr.rows if r["item"]["source"] == src) for src in ("BDNS", "EU")}
            st.caption(t("Developer view: calls sent to the AI by source: BDNS {b}, EU portal {e}.", b=n_src["BDNS"], e=n_src["EU"]))
        if rr.rows and not strong:
            show_no_strong_match(ps.normalise(current_profile()), bool(potential))
        if strong:
            st.subheader(t("Strong matches ({n})", n=len(strong)))
            st.caption(t("Relevant to your project and no known blocker."))
            for row in strong:
                show_ranked(row)
        if potential:
            st.subheader(t("Potential matches ({n})", n=len(potential)))
            st.caption(t("Relevant to your project, but something is still unverified or doubtful (see \"To check\" on each card): check it before you decide."))
            for row in potential:
                show_ranked(row)
        if need_amt and (strong or potential) and not ranking.single_call_can_cover(strong + potential, need_amt, st.session_state.get("elig")):
            st.info(t("No single call is confirmed to cover the {need} you need. Plan to combine sources: more than one grant, "
                      "a private foundation, your own co-funding.", need=money(need_amt)))
        if not_rec:
            with st.expander(t("Not recommended ({n})", n=len(not_rec))):
                st.caption(t("Ineligible according to the rules, issued in another part of Spain, off-topic or far too small for what you need. They are kept here so you can see why; they cannot be chosen."))
                for row in not_rec:
                    show_ranked(row, actionable=False)
        hidden = [r for r in rr.rows if r["item"]["key"] in gone]
        if hidden:
            with st.expander(t("Marked not relevant ({n})", n=len(hidden))):
                for r in hidden:
                    h1, h2 = st.columns([4, 1], vertical_alignment="center")
                    h1.markdown(f"- {r['item']['call'].get('title') or t('(no title)')}")
                    h2.button(t("Undo"), key=f"undo_{r['item']['key']}", on_click=set_dismissed, args=(r["item"]["key"], False))
        if rr.unranked:
            with st.expander(t("{n} calls without a usable AI ranking", n=len(rr.unranked))):
                for it in rr.unranked:
                    st.markdown(f"- {it['call'].get('title')} ([link]({it['call']['link']}))")


    nav(3)

# ---------------------------------------------------------------------- 5 draft
def chosen_row():
    """The ranked row of the grant the user chose in the Rank tab (None if nothing is chosen)."""
    rr_ = st.session_state.get("rank_result")
    key_ = st.session_state.get("chosen_grant")
    if rr_ is None or key_ is None:
        return None
    return next((r for r in rr_.rows if r["item"]["key"] == key_), None)


def row_group(row: dict) -> tuple[str, str]:
    """(group, why) of a ranked row as the Rank step shows it now (AI answer, rules check, size against the need)."""
    return ranking.group_of(row, gap_fit.need_amount(result, current_needs()), (st.session_state.get("elig") or {}).get(row["item"]["key"]),
                            date.today(), current_profile())


def show_shortlist() -> None:
    """The calls saved with 'Save to shortlist' (Rank step): pick one to draft, or remove it. A call that is Not
    recommended (for example after the rules check) is not offered here."""
    rr_ = st.session_state.get("rank_result")
    keys = st.session_state.get("shortlist") or []
    rows = [r for k in keys for r in (rr_.rows if rr_ else []) if r["item"]["key"] == k and row_group(r)[0] != ranking.GROUP_NOT]
    if not rows:
        return
    with st.expander(t("Your shortlist ({n})", n=len(rows)), expanded=True):
        for r in rows:
            c = r["item"]["call"]
            dl = guardrails.call_deadline(c)
            h1, h2, h3 = st.columns([4, 1, 1], vertical_alignment="center")
            h1.markdown(f"**{c.get('title') or t('(no title)')}**" + (f"  \n{t('Deadline (checked in code)')}: {i18n.short_date(dl)}" if dl else ""))
            h2.button(t("Draft this one"), key=f"pick_{r['item']['key']}", on_click=choose_grant, args=(r["item"]["key"], c.get("title")))
            h3.button(t("Remove from shortlist"), key=f"unsave_{r['item']['key']}", on_click=toggle_shortlist, args=(r["item"]["key"],))


with tab_draft, guarded(mark("Draft")):
    _rr_top = st.session_state.get("rank_result")
    _kw_top = st.session_state.get("kw_suggestion")
    if _rr_top is not None and _rr_top.integrity.get("flag"):
        show_integrity(_rr_top.integrity)
    elif _kw_top is not None and _kw_top.integrity.get("flag"):
        show_integrity(_kw_top.integrity)
    show_shortlist()
    row = chosen_row()
    if row is not None and row_group(row)[0] == ranking.GROUP_NOT:
        st.error(t("**{title}** is now marked Not recommended: {why}. Choose another call in **4 · Rank**.",
                   title=row["item"]["call"].get("title") or t("(no title)"),
                   why=t(row_group(row)[1], share=f"{gap_fit.IMPOSSIBLE_BELOW:.0%}")))
    elif row is None:
        st.info(t("No grant chosen yet. Choose one in **4 · Rank** (button \"Choose this grant\"), then come back."))
    else:
        it, c = row["item"], row["item"]["call"]
        key = it["key"]
        st.subheader(c.get("title") or t("(no title)"))
        dl = guardrails.call_deadline(c)
        st.markdown(t("Deadline (checked in code): **{date}**", date=i18n.short_date(dl) if dl else t("not found")))
        show_closing(c)
        st.caption(t("To write the draft, your mission, budget, focus areas, project idea and the funding you are looking for, plus the call's text, are "
                     "sent to Claude (Anthropic). Your organisation name is not sent. "
                     "Section: no budget (out of scope)."))
        codes = list(drafting.LANGUAGES)
        lang = st.selectbox(t("Language of the draft"), codes, key=f"draft_lang_{key}",
                            index=codes.index(drafting.default_language(it["source"])),
                            format_func=lambda k: drafting.LANGUAGE_LABELS[k],
                            help=t("Spanish by default for Spanish calls, English for EU calls."))
        st.markdown("  \n".join(f"[{label}]({url})" for label, url in guardrails.call_links(c, doc_lang=lang, label_lang=i18n.current())))
        wkey = lambda sec: f"draft_{key}_{lang}_{sec}"   # noqa: E731
        stored = st.session_state.get("draft")
        has_draft = bool(stored and stored["key"] == key and stored["lang"] == lang)
        edited = has_draft and any(st.session_state.get(wkey(sec), "") != stored["orig"][sec] for sec in drafting.SECTIONS)
        replace = False
        if edited:
            replace = st.checkbox(t("Replace my edits with a new draft"), value=False, key="draft_replace",
                                  help=t("You have edited this draft. Writing a new one would overwrite your text."))
        force = st.checkbox(t("Force a new AI run (ignore the saved answer)"), value=False, key="draft_force")

        # The API is called ONLY inside this click handler, never on a rerun.
        if st.button(t("Write draft"), type="primary"):
            if edited and not replace:
                st.warning(t("You have edited this draft. Tick 'Replace my edits with a new draft' first, or keep editing."))
            else:
                try:
                    profile = ps.normalise(current_profile())
                    with st.spinner(t("Reading the call's rules and asking Claude to write the draft…")):
                        res_ = drafting.write_draft(profile, it, lang, rank_ai=row["ai"], today=date.today(),
                                                    force=force, offline=offline, budget=BUDGET,
                                                    cache_dir=session_cache_dir("drafting"))
                    st.session_state["draft"] = {"key": key, "lang": lang, "result": res_, "orig": dict(res_.sections)}
                    stamp("draft")
                    for sec in drafting.SECTIONS:
                        st.session_state[wkey(sec)] = res_.sections[sec]
                    stored, has_draft = st.session_state["draft"], True
                except (drafting.DraftError, ranking.RankingError, cost_log.CostLogError, ps.ProfileError) as e:
                    st.error(str(e))

        if DEV and online.budget_line(BUDGET):      # after the click handler, so a run just made is already counted
            st.caption(online.budget_line(BUDGET))
        if has_draft:
            res_ = stored["result"]
            show_results_for("draft")
            show_stale("draft")
            st.warning(drafting.DISCLAIMER[i18n.current()])
            if DEV:
                st.info(t("**This run:** ") + res_.cost.line())
            for n in res_.rules.notes:
                st.warning(n)
            if res_.rules.read_rules and not res_.rules.notes:      # a note means it was only partly read: no "read" banner
                st.success(t("The call's rules text was read for this draft")
                           + (f" ({res_.rules.doc_name})." if res_.rules.doc_name else "."))
            for w in res_.warnings:
                st.warning(w)
            heads = drafting.HEADINGS[lang]
            texts = {}
            for sec in drafting.SECTIONS:
                texts[sec] = st.text_area(heads[sec], key=wkey(sec), height=220)
            n_mark = sum(tx.count(guardrails.VERIFY) for tx in texts.values())
            n_unmarked = sum(guardrails.count_unmarked(tx, current_profile()) for tx in texts.values())
            st.caption(t("**{n}** item(s) marked {marker}: numbers, dates or amounts that are not in "
                         "your profile. Check each one before you use the text.", n=n_mark, marker=guardrails.VERIFY))
            if n_unmarked:
                st.warning(t("{n} number(s) or date(s) in your edited text are not in your profile and not marked "
                             "{marker}. Check them or add the marker.", n=n_unmarked, marker=guardrails.VERIFY))
            st.markdown(t("### Questions before you submit"))
            for g in drafting.GROUPS:
                if res_.questions.get(g):
                    st.markdown(f"**{t(g)}**\n" + "\n".join(f"- {q}" for q in res_.questions[g]))
            d1, d2 = st.columns(2)
            base = f"draft_{c.get('bdns_code') or c.get('id')}_{lang}"
            d1.download_button(t("Download .md"), drafting.export(c, lang, texts, res_.questions, "md", qlang=res_.ui_language),
                               file_name=base + ".md", mime="text/markdown")
            d2.download_button(t("Download .txt"), drafting.export(c, lang, texts, res_.questions, "txt", qlang=res_.ui_language),
                               file_name=base + ".txt", mime="text/plain")


    nav(4)

# ---------------------------------------------------------------------- costs
if DEV:
    with tab_costs, guarded(mark("Costs")):
        st.caption(t("What the AI steps cost, from the run log (counts and cost only: no profile or call text is logged). "
                     "Searching BDNS and the EU portal is free. 'Cost per task' = what one Rank or one Draft costs."))
        steps = cost_log.by_step()
        labels = {"profile": t("1 · Fill profile from a document (AI, Haiku)"), "keywords": t("3 · Suggest keywords (AI, Haiku)"), "ranking": t("4 · Rank (AI ranking of up to 20 calls)"),
                  "eligibility": t("4 · Check eligibility in the rules (AI, Haiku)"), "drafting": t("5 · Draft (first application draft)")}
        col = {"Step": t("Step"), "Billed runs": t("Billed runs"), "From cache": t("From cache"),
               "Input tokens": t("Input tokens"), "Output tokens": t("Output tokens"), "Total $": t("Total $"),
               "Cost per task $": t("Cost per task $")}
        rows = [{col["Step"]: t("3 · Search (BDNS + EU portal)"), col["Billed runs"]: "-", col["From cache"]: "-",
                 col["Input tokens"]: "-", col["Output tokens"]: "-", col["Total $"]: t("0.0000 (free)"),
                 col["Cost per task $"]: "0.0000"}]
        for key in ("profile", "keywords", "ranking", "eligibility", "drafting"):
            s = steps.get(key)
            if s:
                rows.append({col["Step"]: labels[key], col["Billed runs"]: str(s["billed_runs"]),
                             col["From cache"]: str(s["cached_runs"]), col["Input tokens"]: f"{s['input_tokens']:,}",
                             col["Output tokens"]: f"{s['output_tokens']:,}", col["Total $"]: f"{s['billed_usd']:.4f}",
                             col["Cost per task $"]: f"{s['avg_usd']:.4f}"})
            else:
                rows.append({col["Step"]: labels[key], col["Billed runs"]: "0", col["From cache"]: "0",
                             col["Input tokens"]: "0", col["Output tokens"]: "0", col["Total $"]: "0.0000",
                             col["Cost per task $"]: "-"})
        total = cost_log.summary()
        rows.append({col["Step"]: t("All steps"), col["Billed runs"]: str(total["billed_runs"]),
                     col["From cache"]: str(total["runs"] - total["billed_runs"]),
                     col["Input tokens"]: f"{total['input_tokens']:,}", col["Output tokens"]: f"{total['output_tokens']:,}",
                     col["Total $"]: f"{total['billed_usd']:.4f}", col["Cost per task $"]: ""})
        st.table(rows)
        if steps.get("ranking", {}).get("billed_runs") and steps.get("drafting", {}).get("billed_runs"):
            both = steps["ranking"]["avg_usd"] + steps["drafting"]["avg_usd"]
            st.metric(t("Average cost to rank and draft one grant"), f"${both:.4f}",
                      help=t("Average billed Rank run + average billed Draft run. Runs answered from the cache cost nothing."))
        if BUDGET is not None:
            st.info(online.budget_line(BUDGET))
        st.markdown(t("**Model in use:** `{model}`. Prices are USD per million tokens, "
                      "verified on {date}; Haiku 5.5 charges the higher rate when a prompt is over "
                      "100,000 tokens (the app refuses to send more than about 50,000).", model=model_label(),
                      date=cost_log.PRICES_VERIFIED_ON))
        st.table(cost_log.price_table())
        st.download_button(t("Download the run log (CSV)"), cost_log.log_as_csv(), file_name="grant_finder_costs.csv",
                           mime="text/csv")
        if ONLINE:
            st.caption(t("Online, this log lives on the server and starts again if the server restarts."))


# ---------------------------------------------------------------------- advanced settings (bottom of the page)
with st.expander(t("Advanced settings"), expanded=False):
    st.checkbox(t("Use saved sample data (offline)"), value=False, key="offline_mode",
                help=t("Always the saved 'discapacidad' sample, no internet needed. Use it if BDNS or the EU "
                       "portal cannot be reached."))
    st.checkbox(t("Developer view"), value=False, key="dev_view",
                help=t("Shows technical details: AI model, tokens, cost per run, spending limits and the Costs tab."))
    st.markdown("**" + t("Connections") + "**")
    st.button(t("Check connections"), on_click=run_connection_check,
              help=t("Tests, from the place where this app runs, whether BDNS and the EU portal answer."))
    conn = st.session_state.get("conn")
    if conn:
        for name, (ok, msg, secs) in conn.items():
            (st.success if ok else st.error)(f"{name}: {msg} ({secs:.1f} s)")
        if not all(ok for ok, _, _ in conn.values()):
            st.info(t("Something is not reachable. You can keep working with the saved sample data, or try again later."))
            st.button(t("Use the saved sample data"), on_click=use_sample_data, key="sample_from_check")
    if DEV:
        st.caption(t("AI key: ") + (t("found") if os.environ.get("ANTHROPIC_API_KEY") else t("NOT found (AI steps will not work)"))
                   + t(" · model: {model}", model=model_label()))
