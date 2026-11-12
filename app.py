"""Grant Finder: Streamlit page for the search step (BDNS).

Run:  streamlit run app.py
Shows open, competitive calls for non-profits. Dates and filters are decided in code (sources/bdns.py).
Only keywords and region go to the API, never private NGO data.
"""
from datetime import date, timedelta

import streamlit as st

from sources import bdns

st.set_page_config(page_title="Grant Finder", page_icon="🔎", layout="wide")

LINK_LABELS = {
    "sede": "Official site of the call",
    "bases": "Official rules (bases reguladoras)",
    "bdns": "BDNS page",
}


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


def show_call(c: dict, deadline_note: str) -> None:
    with st.container(border=True):
        st.markdown(f"**{c['title'] or '(no title)'}**")
        cols = st.columns(4)
        cols[0].markdown(f"**Deadline**  \n{deadline_note}")
        cols[1].markdown(f"**Budget**  \n{money(c['budget'])}")
        cols[2].markdown(f"**Body**  \n{c['body'] or 'not stated'}")
        cols[3].markdown(f"**Region**  \n{', '.join(r.split(' - ')[-1].strip() for r in c['regions']) or 'not stated'}")
        label = LINK_LABELS.get(c["link_source"], "Link")
        st.markdown(f"[{label}]({c['link']})")
        if c["verify_link"]:
            st.warning("**Verify:** this is only the BDNS page; the call's own website was not listed. "
                       "Check the original call before relying on it.")
        # Texts below come from the call and are untrusted: shown, never acted on.
        st.caption(f"BDNS {c['bdns_code']} · {c['type']}" + (f" · {c['theme']}" if c["theme"] else ""))


st.title("🔎 Grant Finder")
st.caption("Open, competitive public grants for non-profits in Spain (source: BDNS). "
           "The app only searches and filters; you decide and apply yourself.")

with st.sidebar:
    st.header("Search")
    offline = st.checkbox("Use saved sample data (offline)", value=False,
                          help="Developer mode: always the saved 'discapacidad' sample, no internet needed.")
    try:
        regs = communities(offline)
    except bdns.BDNSError as e:
        regs = []
        st.error(f"Could not load the region list. {e}")
    reg_names = {r["name"]: r for r in regs}
    default = ["CATALUÑA"] if "CATALUÑA" in reg_names else []
    chosen = st.multiselect("Region (national calls are always included)", sorted(reg_names), default=default)
    pages = st.number_input("Pages to search per keyword (50 results each)", min_value=1, max_value=20, value=4)
    theme_map = themes(offline)
    theme = st.selectbox("Theme (optional)", ["Any"] + sorted(theme_map),
                         help="Narrows every search to one BDNS theme, e.g. social services.")
    months = st.slider("Calls published in the last … months", 1, 12, 6)

keywords = st.text_input("Keywords (comma-separated, one search per keyword)",
                         placeholder="discapacidad, inclusión social, infancia")
st.caption("Leave the keywords empty to browse everything for the chosen region(s).")

if st.button("Search", type="primary"):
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
    finally:
        bar.empty()

if "result" in st.session_state:
    res, kws, chosen_regions = st.session_state["result"]
    what = ", ".join(kws) if kws else "all topics"
    st.subheader(f"{len(res.open_calls)} open calls · {what}")
    st.caption(f"Region: {', '.join(chosen_regions) or 'national only'} + national. "
               f"{res.searched} calls found by the search, {sum(res.removed.values())} removed by the filters.")

    if res.queries:
        with st.expander(f"{len(res.queries)} searches were run (Spanish + Catalan + generic NGO terms)"):
            st.write(", ".join(res.queries))

    if res.searched == 0:
        st.info("The search found nothing. Try other keywords, more months or more pages.")
    elif not res.open_calls and not res.verify_calls:
        st.info("Nothing left after filtering. Try other keywords, a wider region or more pages.")

    for c in res.open_calls:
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
