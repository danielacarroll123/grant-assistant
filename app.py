"""Grant Finder: Streamlit app. Tabs: Profile, Funding gap, Search (BDNS + EU portal).

Run:  streamlit run app.py
Shows open, competitive calls for non-profits. Dates and filters are decided in code (sources/bdns.py).
Only keywords and region go to the API, never private NGO data (names, budgets, funding stay local).
"""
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
import funding_gap as fg
import gap_fit
import guardrails
import keywords as kw_mod
import online
import profile_store as ps
import ranking
from sources import bdns, eu_portal

st.set_page_config(page_title="Grant Finder", page_icon="🔎", layout="wide")

online.load_secrets_into_env()
ONLINE = online.is_online()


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
        st.error(f"Something went wrong in the {step} step ({type(e).__name__}). Nothing was lost on this page: try the "
                 "step again or reload the page. If it keeps happening, tell the app owner.")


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
            st.session_state["callback_error"] = (f"Something went wrong ({type(e).__name__}). Nothing was lost: try "
                                                  "again or reload the page. If it keeps happening, tell the app owner.")
    return wrapper


def model_label() -> str:
    try:
        return cost_log.current_model()
    except cost_log.CostLogError:
        return "invalid AI_MODEL setting"


@safe_callback
def use_sample_data() -> None:
    st.session_state["offline_mode"] = True


@safe_callback
def run_connection_check() -> None:
    st.session_state["conn"] = {"BDNS (Spanish grants)": bdns.ping(), "EU Funding & Tenders Portal": eu_portal.ping()}


def password_gate() -> bool:
    """Online mode only: nothing else is shown until the shared password is entered. Fails closed."""
    if st.session_state.get("authed"):
        return True
    st.title("🔎 Grant Finder")
    expected = online.setting("APP_PASSWORD")
    if not expected:
        st.error("This app is online but no password is configured (APP_PASSWORD), so it stays closed. "
                 "Please tell the app owner.")
        return False
    attempts = st.session_state.get("pw_attempts", 0)
    if attempts >= online.MAX_ATTEMPTS:
        st.error("Too many wrong passwords in this session. Reload the page to try again.")
        return False
    st.caption("Prototype for testing. Do not enter real personal data: the texts you write (mission, project idea, "
               "...) are sent to Claude (Anthropic) when you use the AI steps.")
    with st.form("login"):
        pw = st.text_input("Password", type="password")
        entered = st.form_submit_button("Enter")
    if entered:
        if online.check_password(pw, expected):
            st.session_state["authed"] = True
            st.rerun()
        st.session_state["pw_attempts"] = attempts + 1
        time.sleep(1)    # slows down guessing
        st.error("Wrong password.")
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
def themes(offline: bool) -> dict[str, int]:
    """Theme (finalidad) name -> id for the optional theme filter."""
    try:
        raw = bdns._read_sample("finalidades.json") if offline else bdns._get("/api/finalidades")
        return {t["descripcion"].title(): t["id"] for t in raw}
    except bdns.BDNSError:
        return {}


def money(v) -> str:
    try:
        return f"€{float(v):,.0f}"
    except (TypeError, ValueError):
        return "not stated"


def show_closing(c: dict) -> None:
    """'Closes in X days' under a card; a warning when it is too soon to prepare an application."""
    note = guardrails.closing_note(c, date.today())
    if note:
        (st.warning if note[1] else st.caption)(note[0])


def show_gap_fit(c: dict) -> None:
    """Timing and size against the funding gap (code only). Nothing is shown until the gap has been calculated."""
    if not gap_fit.usable(result):
        return
    f = gap_fit.assess(c, result)
    icon = "🟠" if f.too_soon else {"ok": "🟢", "late": "🟠", "unknown": "⚪"}[f.timing_level]
    size_icon = {"ok": "🟢", "warn": "🟠", "info": "⚪"}[f.size_level]
    st.markdown(f"**Funding gap fit**  \n{icon} {f.timing}  \n{size_icon} {f.size}")
    st.caption(gap_fit.ESTIMATE_LINE)


def show_call(c: dict, deadline_note: str) -> None:
    with st.container(border=True):
        st.markdown(f"**{c['title'] or '(no title)'}**")
        cols = st.columns(4)
        cols[0].markdown(f"**Deadline**  \n{deadline_note}")
        cols[1].markdown(f"**Budget**  \n{money(c['budget'])}")
        cols[2].markdown(f"**Body**  \n{c['body'] or 'not stated'}")
        cols[3].markdown(f"**Region**  \n{', '.join(r.split(' - ')[-1].strip() for r in c['regions']) or 'not stated'}")
        show_closing(c)
        show_gap_fit(c)
        if c.get("text_end") or c.get("text_start"):
            st.text("Application period (text from the call, not a date):\n"
                    f"  opens:  {c.get('text_start') or 'not stated'}\n"
                    f"  closes: {c.get('text_end') or 'not stated'}")
        st.markdown("  \n".join(f"[{label}]({url})" for label, url in guardrails.call_links(c)))
        # Texts below come from the call and are untrusted: shown, never acted on.
        st.caption(f"BDNS {c['bdns_code']} · {c['type']}" + (f" · {c['theme']}" if c["theme"] else ""))


ELIG_LABEL = {"eligible": ("🟢", "Looks eligible"), "unclear": ("🟡", "Eligibility unclear: check"),
              "not_eligible": ("🔴", "Probably not eligible")}
YES_NO_LABEL = {"yes": "yes", "no": "no", "unknown": "not clear from the text"}
SIZE_LABEL = {"too_small": "small for your needs", "fits": "fits your budget", "too_large": "large for your budget",
              "unknown": "not clear"}


@safe_callback
def choose_grant(key: str, title) -> None:
    """Callback: runs before the page redraws, so the banner above the cards shows the choice at once."""
    st.session_state["chosen_grant"] = key
    st.session_state["chosen_title"] = title


def show_ranked(row: dict) -> None:
    """One ranked call. Title, deadline and link come from code (our call data); the AI text is only advice."""
    it, ai, c = row["item"], row["ai"], row["item"]["call"]
    icon, label = ELIG_LABEL[ai["eligibility"]]
    with st.container(border=True):
        st.markdown(f"**{c.get('title') or '(no title)'}**")
        a, b, d = st.columns([1, 2, 2])
        a.metric("Fit (AI)", f"{ai['fit_score']}/100")
        b.markdown(f"**Eligibility (AI)**  \n{icon} {label}")
        d.markdown(f"**Deadline (checked in code)**  \n{guardrails.call_deadline(c).strftime('%d %b %Y')}")
        show_closing(c)
        show_gap_fit(c)
        st.write(ai["reason"])
        if ai["questions"]:
            st.markdown("**Questions for you:**\n" + "\n".join(f"- {q}" for q in ai["questions"]))
        if ai["missing_requirements"]:
            st.markdown("**Possibly missing:**\n" + "\n".join(f"- {q}" for q in ai["missing_requirements"]))
        known = []
        if ai["cofunding_needed"] != "unknown":
            known.append(f"Co-funding needed: {YES_NO_LABEL[ai['cofunding_needed']]}"
                         + (f" ({ai['cofunding_note']})" if ai["cofunding_note"] else ""))
        if ai["consortium_needed"] != "unknown":
            known.append(f"Consortium/partners needed: {YES_NO_LABEL[ai['consortium_needed']]}")
        if ai["grant_size_vs_budget"] != "unknown":
            known.append(f"Grant size vs your budget: {SIZE_LABEL[ai['grant_size_vs_budget']]}"
                         + (f" ({ai['size_note']})" if ai["size_note"] else ""))
        if known:
            st.caption(" · ".join(known))
        checks = ranking.rule_checks(ai)
        if checks:
            st.markdown("**Not clear from the short call data (the full rules are read only for the grant you choose):**\n"
                        + "\n".join(f"- {q}" for q in checks))
        if it["source"] == "BDNS":
            st.markdown("  \n".join(f"[{label}]({url})" for label, url in guardrails.call_links(c)))
            st.caption(f"BDNS {c['bdns_code']} · region {', '.join(r.split(' - ')[-1].strip() for r in c['regions'])}")
        else:
            st.markdown(f"[Official call page (EU Funding & Tenders Portal)]({c['link']})")
            st.caption(f"{c['id']} · EU calls often need partners and co-financing.")
        st.button("Choose this grant", key=f"choose_{it['key']}", on_click=choose_grant,
                  args=(it["key"], c.get("title")),
                  help="You decide. The AI only recommends. Nothing is submitted.")


def show_eu_call(c: dict, deadline_note: str) -> None:
    with st.container(border=True):
        st.markdown(f"**{c['title'] or '(no title)'}**")
        cols = st.columns(4)
        cols[0].markdown(f"**Deadline**  \n{deadline_note}")
        cols[1].markdown(f"**Programme**  \n{c['programme']}")
        size = ("not stated" if not c["max_grant"] else
                f"{money(c['min_grant'])} to {money(c['max_grant'])}" if c["min_grant"] else f"up to {money(c['max_grant'])}")
        cols[2].markdown(f"**Grant size**  \n{size}")
        # EU calls are chosen by programme (NGO-relevant ones), not by keyword: only say "matches" when it does
        cols[3].markdown("**Your keywords**  \n" + ("matches" if c["keyword_match"] else "listed by NGO programme"))
        show_closing(c)
        show_gap_fit(c)
        st.markdown(f"[Official call page (EU Funding & Tenders Portal)]({c['link']})")
        st.caption(f"{c['id']} · {c['type_of_action'] or 'type not stated'} · portal status: {c['portal_status']}")
        st.info("EU calls often need partners from several countries and co-financing: "
                "check the call conditions before applying.")



# ----------------------------------------------------------------- profile state

PROFILE_KEYS = {"name": "p_name", "mission": "p_mission", "region": "p_region", "legal_form": "p_legal",
                "staff": "p_staff", "volunteers": "p_volunteers", "annual_budget": "p_budget",
                "beneficiaries": "p_beneficiaries", "project_idea": "p_idea", "lead_months": "p_lead"}


def apply_profile_to_state(p: dict) -> None:
    """Put a (validated) profile into the form widgets. Must run before the widgets are drawn."""
    for field_name, key in PROFILE_KEYS.items():
        st.session_state[key] = p[field_name]
    st.session_state["p_focus"] = ", ".join(p["focus_areas"])
    st.session_state["p_funding_initial"] = funding_columns(p["funding"])
    st.session_state["p_funding_current"] = list(p["funding"])
    st.session_state["editor_version"] = st.session_state.get("editor_version", 0) + 1  # resets the table
    st.session_state["search_keywords"] = ps.focus_keywords(p)
    st.session_state["search_eu_keywords"] = ""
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
    p["funding"] = [{**r, "start": ps._iso(r.get("start")), "end": ps._iso(r.get("end"))}
                    for r in st.session_state.get("p_funding_current", [])]
    return p


@safe_callback
def load_selected_profile() -> None:
    try:
        apply_profile_to_state(ps.load_profile(st.session_state["profile_to_load"]))
        st.session_state["profile_msg"] = ("success", f"Loaded '{st.session_state['profile_to_load']}'.")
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
        st.session_state["profile_msg"] = ("success", f"Loaded your profile from '{f.name}'.")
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


with st.sidebar:
    st.header("Settings")
    offline = st.checkbox("Use saved sample data (offline)", value=False, key="offline_mode",
                          help="Always the saved 'discapacidad' sample, no internet needed. Use it if BDNS or the EU "
                               "portal cannot be reached.")
    try:
        regs = communities(offline)
    except bdns.BDNSError as e:
        regs = []
        st.error(f"Could not load the region list. {e}")
    reg_names = {r["name"]: r for r in regs}
    if "search_regions" not in st.session_state:
        st.session_state["search_regions"] = ["CATALUÑA"] if "CATALUÑA" in reg_names else []
    st.session_state["search_regions"] = [r for r in st.session_state["search_regions"] if r in reg_names]
    with st.expander("Connections"):
        st.button("Check connections", on_click=run_connection_check,
                  help="Tests, from the place where this app runs, whether BDNS and the EU portal answer.")
        conn = st.session_state.get("conn")
        if conn:
            for name, (ok, msg, secs) in conn.items():
                (st.success if ok else st.error)(f"{name}: {msg} ({secs:.1f} s)")
            if not all(ok for ok, _, _ in conn.values()):
                st.info("Something is not reachable. You can keep working with the saved sample data, or try again later.")
                st.button("Use the saved sample data", on_click=use_sample_data, key="sample_from_check")
        st.caption("AI key: " + ("found" if os.environ.get("ANTHROPIC_API_KEY") else "NOT found (AI steps will not work)")
                   + f" · model: {model_label()}")


st.title("🔎 Grant Finder")
st.caption("Open, competitive public grants for non-profits in Spain (source: BDNS). "
           "The app only searches and filters; you decide and apply yourself.")

_cb_error = st.session_state.pop("callback_error", None)
if _cb_error:
    st.error(_cb_error)
result = None   # set by the Funding gap tab; the Rank tab reads it, even if that tab failed
tab_profile, tab_gap, tab_search, tab_rank, tab_draft, tab_costs = st.tabs(
    ["1 · Profile", "2 · Funding gap", "3 · Search", "4 · Rank", "5 · Draft", "Costs"])

# ---------------------------------------------------------------------- 1 profile
with tab_profile, guarded("Profile"):
    if ONLINE:
        st.caption("Nothing is saved on the server. Your profile lives in this browser session only: download it as a "
                   "file to keep it and upload it next time. Searches only use your focus-area keywords. When you click "
                   "Rank with AI, your mission, budget, focus areas and project idea are sent to Claude (Anthropic); "
                   "your organisation name is not.")
        saved = [ps.EXAMPLE_SLUG] if (ps.PROFILE_DIR / f"{ps.EXAMPLE_SLUG}.json").is_file() else []
    else:
        st.caption("Saved only on this computer in data/profiles/ (git-ignored). Searches only use your "
                   "focus-area keywords. When you click Rank with AI, your mission, budget, focus areas and project "
                   "idea are sent to Claude (Anthropic); your organisation name is not.")
        saved = ps.list_profiles()
    c1, c2 = st.columns([3, 1], vertical_alignment="bottom")
    c1.selectbox("Load the example profile" if ONLINE else "Load a saved profile", saved, key="profile_to_load",
                 format_func=lambda s: f"{s} (example)" if s == ps.EXAMPLE_SLUG else s,
                 index=None, placeholder="Choose a profile")
    c2.button("Load", on_click=load_selected_profile, disabled=not st.session_state.get("profile_to_load"))
    if ONLINE:
        st.file_uploader("Upload my profile (JSON)", type=["json"], key="profile_upload", on_change=load_uploaded_profile,
                         help="A file you downloaded here before (max 1 MB). To load the same file again after "
                              "editing, remove it first.", max_upload_size=1)

    msg = st.session_state.pop("profile_msg", None)
    if msg:
        getattr(st, msg[0])(msg[1])

    st.text_input("Organisation name", key="p_name")
    st.text_area("Mission", key="p_mission", height=90)
    a, b = st.columns(2)
    region_options = sorted(reg_names)
    if st.session_state["p_region"] and st.session_state["p_region"] not in region_options:
        region_options.append(st.session_state["p_region"])
    a.selectbox("Region", [""] + region_options, key="p_region",
                help="Used to pre-select the region in the search. National calls are always included.")
    b.selectbox("Legal form", ps.LEGAL_FORMS, key="p_legal")
    a, b, c = st.columns(3)
    a.number_input("Staff (people)", min_value=0, step=1, key="p_staff")
    b.number_input("Volunteers (people)", min_value=0, step=1, key="p_volunteers")
    c.number_input("Annual budget (€)", min_value=0.0, step=1000.0, format="%.0f", key="p_budget")
    st.text_area("Beneficiaries (who you serve)", key="p_beneficiaries", height=70)
    st.text_input("Focus areas (comma-separated)", key="p_focus",
                  help="Short topics such as 'discapacidad, infancia'. They can pre-fill the search keywords.")
    st.text_area("Project idea", key="p_idea", height=90)

    if ONLINE:
        try:
            profile_json = ps.dumps(current_profile())
            try:
                fname = ps.slugify(st.session_state.get("p_name") or "") + ".json"
            except ps.ProfileError:
                fname = "profile.json"
            st.download_button("Download my profile (JSON)", profile_json, file_name=fname, mime="application/json",
                               type="primary")
        except ps.ProfileError as e:
            st.caption(f"The download is available once the profile is valid: {e}")
    else:
        s1, s2 = st.columns([3, 1], vertical_alignment="bottom")
        save_name = s1.text_input("Save as", key="save_name", placeholder="Leave empty to use the organisation name",
                                  help="The file name in data/profiles/. The example cannot be overwritten.")
        if s2.button("Save profile", type="primary"):
            try:
                path = ps.save_profile(current_profile(), name=save_name.strip() or None)
                st.success(f"Saved to data/profiles/{path.name}")
            except ps.ProfileError as e:
                st.error(str(e))

# ------------------------------------------------------------------ 2 funding gap
with tab_gap, guarded("Funding gap"):
    st.caption(f"Annual budget from your profile: **€{st.session_state['p_budget']:,.0f}**. "
               "List the grants and other funding you already have confirmed.")
    st.markdown("**Current funding**")
    edited = st.data_editor(
        st.session_state["p_funding_initial"], num_rows="dynamic", width="stretch",
        key=f"funding_editor_{st.session_state['editor_version']}",
        column_config={
            "name": st.column_config.TextColumn("Grant / funding", required=True),
            "amount": st.column_config.NumberColumn("Amount (€)", min_value=0, format="%.0f", required=True),
            "start": st.column_config.DateColumn(
                "Start date (optional)", help="Leave empty if it's a 12-month grant."),
            "end": st.column_config.DateColumn("End date", required=True),
        })
    st.caption("**Start date:** leave it empty if it's a 12-month grant. It is then assumed to run for 12 months "
               "ending on the end date. If the grant is longer or shorter, enter its start date.")
    rows = rows_from_editor(edited)
    st.session_state["p_funding_current"] = rows

    lead = st.number_input("Lead time (months)", min_value=0, max_value=fg.MAX_LEAD_MONTHS, step=1, key="p_lead",
                           help="Grant money arrives months after the deadline. The apply-by date is the date "
                                "your money runs out minus this lead time.")

    grants, row_errors = fg.clean_grants(rows)
    if row_errors:
        st.warning("These rows are ignored in the calculation until you fix them:\n\n"
                   + "\n".join(f"- {e}" for e in row_errors))
    try:
        result = fg.compute_gap(st.session_state["p_budget"], grants, date.today(), int(lead))
    except fg.FundingGapError as e:
        result = None
        st.error(str(e))

    if result is not None:
        (st.warning if result.apply_asap else st.info if result.budget == 0 else st.success)(fg.headline(result))
        if result.budget > 0:
            m = st.columns(4)
            m[0].metric("Funding gap (12 months)", f"€{result.gap:,.0f}")
            m[1].metric("Confirmed funding (12 months)", f"€{result.confirmed:,.0f}")
            m[2].metric("Money runs out", fg.fmt_date(result.runs_out))
            m[3].metric("Apply by", "As soon as possible" if result.apply_asap else fg.fmt_date(result.apply_by))
            st.caption(fg.assumptions_line(result.lead_months))
            with st.expander("How was this calculated?"):
                st.markdown(
                    f"- Budget for the next 12 months ({fg.fmt_date(result.today)} to {fg.fmt_date(result.window_end)}): "
                    f"**€{result.budget:,.0f}**\n"
                    f"- Confirmed funding inside that window (table below): **€{result.confirmed:,.0f}**\n"
                    f"- Gap = budget − confirmed funding = **€{result.gap:,.0f}** (never below 0)\n"
                    f"- Money runs out on **{fg.fmt_date(result.runs_out)}**: the first day the funding received "
                    f"since today is lower than the spending since today\n"
                    f"- Apply by = that date − {result.lead_months} months = "
                    + ("**already in the past: apply as soon as possible**" if result.apply_asap
                       else f"**{fg.fmt_date(result.apply_by)}**"))
                if result.lines:
                    st.table([{"Grant": ln.name, "Amount": f"€{ln.amount:,.0f}",
                               "Period used": f"{fg.fmt_date(ln.start)} to {fg.fmt_date(ln.end)}"
                                              + (" (start assumed)" if ln.start_assumed else ""),
                               "Counted in the 12 months": f"€{ln.counted:,.0f}", "Note": ln.note}
                              for ln in result.lines])
                else:
                    st.write("No funding listed yet: the whole budget is the gap.")

# ----------------------------------------------------------------------- 3 search
with tab_search, guarded("Search"):
    with st.expander("Search settings (region, pages, theme, months)", expanded=False):
        chosen = st.multiselect("Region (national calls are always included)", sorted(reg_names), key="search_regions",
                                help="Pre-filled from your profile.")
        pages = st.number_input("Pages to search per keyword (50 results each)", min_value=1, max_value=20, value=4)
        theme_map = themes(offline)
        theme = st.selectbox("Theme (optional)", ["Any"] + sorted(theme_map),
                             help="Narrows every search to one BDNS theme, e.g. social services.")
        months = st.slider("Calls published in the last … months", 1, 12, 6)
    st.button("Fill keywords from my profile's focus areas", on_click=fill_keywords_from_profile,
              help="Copies the focus areas into the keyword box. You can still edit them. "
                   "Only these keywords are sent to the search, never names, budgets or funding.")
    st.button("Suggest keywords from my profile (AI)", on_click=suggest_keywords,
              help="Sends only your mission, focus areas and project idea to Claude Haiku (not the name, budget or "
                   "funding). Fills both keyword boxes with topic words; you can edit them before searching.")
    if st.session_state.get("kw_error"):
        st.error(st.session_state["kw_error"])
    sug = st.session_state.get("kw_suggestion")
    if sug is not None:
        st.info("**Suggestion:** " + sug.cost.line())
        if sug.dropped:
            st.caption("Removed by the app's checks: " + "; ".join(f"{w} ({why})" for w, why in sug.dropped))
    keywords = st.text_input("Keywords (comma-separated, one search per keyword)", key="search_keywords",
                             placeholder="e.g. discapacidad, inclusión social, infancia",
                             help="Spanish or Catalan words (the BDNS database is in Spanish).")
    eu_keywords = st.text_input("EU portal keywords (in English)", key="search_eu_keywords", placeholder="e.g. social inclusion, disability",
                                help="The EU portal is in English. Leave empty to skip the EU search.")
    st.caption("Leave the keywords empty to browse everything for the chosen region(s).")
    search_sort = st.selectbox("Sort the results by", [gap_fit.SORT_DEADLINE, gap_fit.SORT_TIMING], key="search_sort",
                               help="Only changes the order shown. 'Best timing' needs the funding gap (tab 2): calls "
                                    "whose money would arrive before yours runs out come first.")
    st.caption("**Exactly these words will be sent when you search.** BDNS: "
               + (", ".join(f"`{k}`" for k in bdns.parse_keywords(keywords)) or "none (browse)")
               + ". EU portal: " + (", ".join(f"`{k}`" for k in eu_portal.parse_keywords(eu_keywords)) or "none (skipped)") + ".")

    if st.button("Search", type="primary"):
        st.session_state.pop("eu_result", None)
        st.session_state.pop("eu_error", None)
        region_ids = [1] + [reg_names[n]["id"] for n in chosen]  # 1 = ES (Spain), always searched
        region_codes = [reg_names[n]["code"] for n in chosen]
        bar = st.progress(0.0, text="Searching BDNS…")

        def progress(done, total):
            bar.progress(done / total, text=f"Checking call details… {done}/{total}")

        try:
            res = bdns.find_calls(keywords, since=date.today() - timedelta(days=30 * months),
                                  regions=region_codes, pages=int(pages), offline=offline,
                                  region_ids=region_ids, progress=progress,
                                  finalidad=theme_map.get(theme))
            st.session_state["result"] = (res, bdns.parse_keywords(keywords), chosen)
        except bdns.BDNSError as e:
            st.session_state.pop("result", None)
            st.error(f"Search failed: {e}")
            st.info("Try again in a moment, or work with the saved sample data meanwhile.")
            st.button("Use the saved sample data instead", on_click=use_sample_data, key="sample_from_search")
        finally:
            bar.empty()

        if eu_keywords.strip():
            with st.spinner("Searching the EU Funding & Tenders Portal…"):
                try:
                    st.session_state["eu_result"] = (
                        eu_portal.find_calls(eu_keywords, offline=offline), eu_portal.parse_keywords(eu_keywords))
                except eu_portal.EUPortalError as e:
                    st.session_state["eu_error"] = str(e)  # the Spanish results stay visible

    n_open = (len(st.session_state["result"][0].open_calls) if "result" in st.session_state else 0) \
        + (len(st.session_state["eu_result"][0].open_calls) if "eu_result" in st.session_state else 0)
    if n_open:
        st.info("Next: go to **4 · Rank** to let the AI rank these calls.")

    if "result" in st.session_state:
        res, kws, chosen_regions = st.session_state["result"]
        what = ", ".join(kws) if kws else "all topics"
        st.subheader(f"{len(res.open_calls)} open calls")
        st.caption(f"Region: {', '.join(chosen_regions) or 'national only'} + national. "
                   f"{res.searched} calls found by the search, {sum(res.removed.values())} removed by the filters.")

        if res.queries:
            with st.expander(f"{len(res.queries)} searches were run (Spanish + Catalan + generic NGO terms)"):
                st.write(f"**Keywords:** {what}")
                st.write(", ".join(res.queries))

        if res.searched == 0:
            st.info("The search found nothing. Try other keywords, more months or more pages.")
        elif not res.open_calls and not res.verify_calls:
            st.info("Nothing left after filtering. Try other keywords, a wider region or more pages.")

        for c in gap_fit.sort_calls(res.open_calls, search_sort, result):
            show_call(c, f"{c['end_date']}")

        if res.verify_calls:
            st.subheader(f"{len(res.verify_calls)} calls without an end date: verify")
            st.caption("BDNS lists no deadline for these. They may be open or closed: check the call before using them.")
            for c in res.verify_calls:
                show_call(c, "none listed: **verify**")

        if res.removed:
            with st.expander("Why were calls removed?"):
                for reason, n in res.removed.most_common():
                    st.write(f"{n} × {reason}")

    if "eu_error" in st.session_state:
        st.divider()
        st.error(f"EU search failed: {st.session_state['eu_error']}")
        st.info("The Spanish results (if any) are still shown. Try the EU search again later, or use the saved sample data.")
        st.button("Use the saved sample data instead", on_click=use_sample_data, key="sample_from_eu")

    if "eu_result" in st.session_state:
        eu_res, eu_kws = st.session_state["eu_result"]
        st.divider()
        st.header("🇪🇺 EU funding (EU Funding & Tenders Portal)")
        st.caption(f"Keywords: {', '.join(eu_kws)}. Only NGO-relevant programmes "
                   f"({', '.join(p.rstrip('-') for p in eu_portal.PROGRAMME_PREFIXES)}); research calls are removed. "
                   f"{eu_res.searched} calls checked, {sum(eu_res.removed.values())} removed by the filters.")
        if not eu_res.open_calls and not eu_res.verify_calls:
            st.info("No open EU calls left after filtering. Try other keywords.")
        st.subheader(f"{len(eu_res.open_calls)} open EU calls")
        for c in gap_fit.sort_calls(eu_res.open_calls, search_sort, result):
            more = [d for d in c["deadlines"] if d > c["next_deadline"]]
            show_eu_call(c, c["next_deadline"] + (f" (later stage: {', '.join(more)})" if more else ""))
        if eu_res.verify_calls:
            st.subheader(f"{len(eu_res.verify_calls)} EU calls without a deadline: verify")
            for c in eu_res.verify_calls:
                show_eu_call(c, "none listed: **verify**")
        if eu_res.removed:
            with st.expander("Why were EU calls removed?"):
                for reason, n in eu_res.removed.most_common():
                    st.write(f"{n} × {reason}")


# ---------------------------------------------------------------------- 4 rank
with tab_rank, guarded("Rank"):
    st.caption("To rank, your mission, budget, focus areas and project idea are sent to Claude (Anthropic). "
               "Your organisation name is not sent.")
    st.caption(f"AI model: `{model_label()}`. The AI only recommends: you choose the grant. "
               "Deadlines and links are checked by the app, not by the AI. Call texts are treated as untrusted data.")

    bd_calls = st.session_state["result"][0].open_calls if "result" in st.session_state else []
    eu_calls = st.session_state["eu_result"][0].open_calls if "eu_result" in st.session_state else []
    searched = "result" in st.session_state or "eu_result" in st.session_state
    if not bd_calls and not eu_calls and searched:
        st.info("Your search found **0 open calls**, so there is nothing to rank. Try unticking offline mode "
                "(sample data has old calls), more months or pages, or Spanish/Catalan keywords. "
                "Calls without an end date ('verify') are not ranked.")
    elif not bd_calls and not eu_calls:
        st.info("No open calls to rank yet. Run a search in the Search tab first. "
                "Calls without an end date ('verify') are not ranked.")
    else:
        n_avail = len(bd_calls) + len(eu_calls)
        st.write(f"**{n_avail} open calls** from your search "
                 f"({len(bd_calls)} Spain, {len(eu_calls)} EU). At most **{ranking.MAX_CALLS}** are sent to the AI, "
                 "chosen by keyword match, region fit and nearest deadline.")
        force = st.checkbox("Force a new AI run (ignore the saved answer)", value=False,
                            help="Normally the same input reuses the saved answer and costs nothing.")
        # The API is called ONLY inside this click handler, never on a rerun.
        if st.button("Rank with AI", type="primary"):
            try:
                profile = ps.normalise(current_profile())
                gap_line = fg.headline(result) if result is not None else "Funding gap not calculated."
                with st.spinner("Asking Claude to rank the calls…"):
                    st.session_state["rank_result"] = ranking.rank(
                        profile, gap_line, bd_calls, eu_calls, today=date.today(), force=force, budget=BUDGET, cache_dir=session_cache_dir("ranking"))
            except (ranking.RankingError, cost_log.CostLogError, ps.ProfileError) as e:
                st.session_state.pop("rank_result", None)
                st.error(str(e))

    if online.budget_line(BUDGET):      # after the click handler, so a run just made is already counted
        st.caption(online.budget_line(BUDGET))
    rr = st.session_state.get("rank_result")
    if rr is not None:
        st.divider()
        st.info("**This run:** " + rr.cost.line())
        tot = cost_log.summary()
        st.caption(f"All runs so far: {tot['billed_runs']} billed, {tot['input_tokens']:,} in / "
                   f"{tot['output_tokens']:,} out tokens, about ${tot['billed_usd']:.4f} in total "
                   f"(prices verified {cost_log.PRICES_VERIFIED_ON}).")
        if rr.selection.available > len(rr.selection.items):
            st.caption(f"Ranked the top {len(rr.selection.items)} of {rr.selection.available} calls.")
        for w in rr.warnings:
            st.warning(w)
        if "chosen_grant" in st.session_state:
            st.success(f"You chose: **{st.session_state.get('chosen_title')}**. "
                       "Go to **5 · Draft** to write a first draft.")
        if not rr.rows:
            st.info("The AI returned no usable ranking. Try again.")
        rank_sort = st.selectbox("Sort the shortlist by", [gap_fit.SORT_FIT, gap_fit.SORT_DEADLINE, gap_fit.SORT_TIMING],
                                 key="rank_sort",
                                 help="Only changes the order shown (no new AI run). The AI's fit score is about your "
                                      "profile only; timing and size are worked out by the app. Probably-not-eligible "
                                      "calls stay last.")
        for row in gap_fit.sort_ranked(rr.rows, rank_sort, result):
            show_ranked(row)
        if rr.unranked:
            with st.expander(f"{len(rr.unranked)} calls without a usable AI ranking"):
                for it in rr.unranked:
                    st.markdown(f"- {it['call'].get('title')} ([link]({it['call']['link']}))")


# ---------------------------------------------------------------------- 5 draft
def chosen_row():
    """The ranked row of the grant the user chose in the Rank tab (None if nothing is chosen)."""
    rr_ = st.session_state.get("rank_result")
    key_ = st.session_state.get("chosen_grant")
    if rr_ is None or key_ is None:
        return None
    return next((r for r in rr_.rows if r["item"]["key"] == key_), None)


with tab_draft, guarded("Draft"):
    row = chosen_row()
    if row is None:
        st.info("No grant chosen yet. Choose one in **4 · Rank** (button \"Choose this grant\"), then come back.")
    else:
        it, c = row["item"], row["item"]["call"]
        key = it["key"]
        st.subheader(c.get("title") or "(no title)")
        dl = guardrails.call_deadline(c)
        st.markdown(f"Deadline (checked in code): **{dl.strftime('%d %b %Y') if dl else 'not found'}**")
        show_closing(c)
        st.caption("To write the draft, your mission, budget, focus areas and project idea, plus the call's text, are "
                   "sent to Claude (Anthropic). Your organisation name is not sent. "
                   f"AI model: `{model_label()}`. Section: no budget (out of scope).")
        codes = list(drafting.LANGUAGES)
        lang = st.selectbox("Language of the draft", codes, key=f"draft_lang_{key}",
                            index=codes.index(drafting.default_language(it["source"])),
                            format_func=lambda k: drafting.LANGUAGE_LABELS[k],
                            help="Spanish by default for Spanish calls, English for EU calls.")
        st.markdown("  \n".join(f"[{label}]({url})" for label, url in guardrails.call_links(c, doc_lang=lang)))
        wkey = lambda sec: f"draft_{key}_{lang}_{sec}"   # noqa: E731
        stored = st.session_state.get("draft")
        has_draft = bool(stored and stored["key"] == key and stored["lang"] == lang)
        edited = has_draft and any(st.session_state.get(wkey(sec), "") != stored["orig"][sec] for sec in drafting.SECTIONS)
        replace = False
        if edited:
            replace = st.checkbox("Replace my edits with a new draft", value=False,
                                  help="You have edited this draft. Writing a new one would overwrite your text.")
        force = st.checkbox("Force a new AI run (ignore the saved answer)", value=False, key="draft_force")

        # The API is called ONLY inside this click handler, never on a rerun.
        if st.button("Write draft", type="primary"):
            if edited and not replace:
                st.warning("You have edited this draft. Tick 'Replace my edits with a new draft' first, or keep editing.")
            else:
                try:
                    profile = ps.normalise(current_profile())
                    with st.spinner("Reading the call's rules and asking Claude to write the draft…"):
                        res_ = drafting.write_draft(profile, it, lang, rank_ai=row["ai"], today=date.today(),
                                                    force=force, offline=offline, budget=BUDGET,
                                                    cache_dir=session_cache_dir("drafting"))
                    st.session_state["draft"] = {"key": key, "lang": lang, "result": res_, "orig": dict(res_.sections)}
                    for sec in drafting.SECTIONS:
                        st.session_state[wkey(sec)] = res_.sections[sec]
                    stored, has_draft = st.session_state["draft"], True
                except (drafting.DraftError, ranking.RankingError, cost_log.CostLogError, ps.ProfileError) as e:
                    st.error(str(e))

        if online.budget_line(BUDGET):      # after the click handler, so a run just made is already counted
            st.caption(online.budget_line(BUDGET))
        if has_draft:
            res_ = stored["result"]
            st.warning(drafting.DISCLAIMER["en"])
            st.info("**This run:** " + res_.cost.line())
            for n in res_.rules.notes:
                st.warning(n)
            if res_.rules.read_rules and not res_.rules.notes:      # a note means it was only partly read: no "read" banner
                st.success("The call's rules text was read for this draft"
                           + (f" ({res_.rules.doc_name})." if res_.rules.doc_name else "."))
            for w in res_.warnings:
                st.warning(w)
            heads = drafting.HEADINGS[lang]
            texts = {}
            for sec in drafting.SECTIONS:
                texts[sec] = st.text_area(heads[sec], key=wkey(sec), height=220)
            n_mark = sum(t.count(guardrails.VERIFY) for t in texts.values())
            n_unmarked = sum(guardrails.count_unmarked(t, current_profile()) for t in texts.values())
            st.caption(f"**{n_mark}** item(s) marked {guardrails.VERIFY}: numbers, dates or amounts that are not in "
                       "your profile. Check each one before you use the text.")
            if n_unmarked:
                st.warning(f"{n_unmarked} number(s) or date(s) in your edited text are not in your profile and not marked "
                           f"{guardrails.VERIFY}. Check them or add the marker.")
            st.markdown("### Questions before you submit")
            for g in drafting.GROUPS:
                if res_.questions.get(g):
                    st.markdown(f"**{g}**\n" + "\n".join(f"- {q}" for q in res_.questions[g]))
            d1, d2 = st.columns(2)
            base = f"draft_{c.get('bdns_code') or c.get('id')}_{lang}"
            d1.download_button("Download .md", drafting.export(c, lang, texts, res_.questions, "md"),
                               file_name=base + ".md", mime="text/markdown")
            d2.download_button("Download .txt", drafting.export(c, lang, texts, res_.questions, "txt"),
                               file_name=base + ".txt", mime="text/plain")


# ---------------------------------------------------------------------- costs
with tab_costs, guarded("Costs"):
    st.caption("What the AI steps cost, from the run log (counts and cost only: no profile or call text is logged). "
               "Searching BDNS and the EU portal is free. 'Cost per task' = what one Rank or one Draft costs.")
    steps = cost_log.by_step()
    labels = {"keywords": "3 · Suggest keywords (AI, Haiku)", "ranking": "4 · Rank (AI ranking of up to 20 calls)", "drafting": "5 · Draft (first application draft)"}
    rows = [{"Step": "3 · Search (BDNS + EU portal)", "Billed runs": "-", "From cache": "-", "Input tokens": "-",
             "Output tokens": "-", "Total $": "0.0000 (free)", "Cost per task $": "0.0000"}]
    for key in ("keywords", "ranking", "drafting"):
        s = steps.get(key)
        if s:
            rows.append({"Step": labels[key], "Billed runs": str(s["billed_runs"]), "From cache": str(s["cached_runs"]),
                         "Input tokens": f"{s['input_tokens']:,}", "Output tokens": f"{s['output_tokens']:,}",
                         "Total $": f"{s['billed_usd']:.4f}", "Cost per task $": f"{s['avg_usd']:.4f}"})
        else:
            rows.append({"Step": labels[key], "Billed runs": "0", "From cache": "0", "Input tokens": "0", "Output tokens": "0",
                         "Total $": "0.0000", "Cost per task $": "-"})
    total = cost_log.summary()
    rows.append({"Step": "All steps", "Billed runs": str(total["billed_runs"]), "From cache": str(total["runs"] - total["billed_runs"]),
                 "Input tokens": f"{total['input_tokens']:,}", "Output tokens": f"{total['output_tokens']:,}",
                 "Total $": f"{total['billed_usd']:.4f}", "Cost per task $": ""})
    st.table(rows)
    if steps.get("ranking", {}).get("billed_runs") and steps.get("drafting", {}).get("billed_runs"):
        both = steps["ranking"]["avg_usd"] + steps["drafting"]["avg_usd"]
        st.metric("Average cost to rank and draft one grant", f"${both:.4f}",
                  help="Average billed Rank run + average billed Draft run. Runs answered from the cache cost nothing.")
    if BUDGET is not None:
        st.info(online.budget_line(BUDGET))
    st.markdown(f"**Model in use:** `{model_label()}`. Prices are USD per million tokens, "
                f"verified on {cost_log.PRICES_VERIFIED_ON}; Haiku 5.5 charges the higher rate when a prompt is over "
                "100,000 tokens (the app refuses to send more than about 50,000).")
    st.table(cost_log.price_table())
    st.download_button("Download the run log (CSV)", cost_log.log_as_csv(), file_name="grant_finder_costs.csv",
                       mime="text/csv")
    if ONLINE:
        st.caption("Online, this log lives on the server and starts again if the server restarts.")
