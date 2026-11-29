"""Iteration 1 (trust): session reset, stale-results warning, minimum profile, Developer view, title, Profile page
layout, card wording. Streamlit AppTest with the fake client; no paid calls."""
import pytest

import gap_fit
import keywords as kw_mod
import profile_store as ps
from sources import bdns
from tests.fakes import FakeClient, make_response
from tests.test_app_draft import chosen, denv, draft_button  # noqa: F401 (fixtures/helpers)
from tests.test_app_rank import APP, env, rank_button, start  # noqa: F401
from tests.test_ranking import bdns as make_call
from streamlit.testing.v1 import AppTest

STALE = "Your profile changed since these results"


def texts(group):
    return " ".join(e.value for e in group)


def empty_app():
    return AppTest.from_file(APP, default_timeout=60).run()


# ---- 1. session reset ------------------------------------------------------------------------------------

def test_loading_a_profile_clears_results_ranking_choice_and_draft(denv):
    at = chosen(start())
    draft_button(at).click().run()
    assert at.session_state["rank_result"] is not None and at.session_state["draft"] is not None
    assert any("You chose" in s.value for s in at.success)
    at.selectbox(key="profile_to_load").select(ps.EXAMPLE_SLUG).run()
    next(b for b in at.button if b.label == "Load").click().run()
    assert not at.exception
    for key in ("result", "eu_result", "rank_result", "chosen_grant", "chosen_title", "draft"):
        assert key not in at.session_state, key
    assert not any(str(k).startswith("draft_") for k in at.session_state)
    assert not any("You chose" in s.value for s in at.success)
    assert not any(b.label == "Choose this grant" for b in at.button)


def test_filling_from_a_document_clears_results_too(denv, monkeypatch, tmp_path):
    import json

    import profile_doc
    from tests.pdfs import REPORT_LINES, make_pdf
    from tests.test_app_profile_doc import GOOD, read_button, upload
    monkeypatch.setattr(profile_doc, "CACHE_DIR", tmp_path / "pcache")
    at = chosen(start())
    assert "rank_result" in at.session_state
    denv._reply = make_response(json.dumps(GOOD), 3000, 250)
    upload(at, make_pdf([REPORT_LINES]))
    read_button(at).click().run()
    assert not at.exception and "rank_result" not in at.session_state and "chosen_grant" not in at.session_state


def test_old_banner_does_not_survive_a_new_profile(denv):
    at = chosen(start())
    assert any("You chose" in s.value for s in at.success)
    at.selectbox(key="profile_to_load").select(ps.EXAMPLE_SLUG).run()
    next(b for b in at.button if b.label == "Load").click().run()
    assert not any("You chose" in s.value for s in at.success)


# ---- 1b. plain edits keep the results and warn ----------------------------------------------------------

def test_plain_edit_keeps_results_and_warns_on_search_rank_and_draft(denv):
    at = chosen(start())
    draft_button(at).click().run()
    assert not any(STALE in w.value for w in at.warning)               # nothing changed yet
    at.number_input(key="n_amount").set_value(5000.0).run()       # the amount is not core: results stay and a warning shows
    assert not at.exception
    assert "rank_result" in at.session_state and "draft" in at.session_state and "chosen_grant" in at.session_state
    assert any(STALE in w.value for w in at.tabs[3].warning)       # Rank
    assert any(STALE in w.value for w in at.tabs[4].warning)       # Draft
    assert any(b.label == "Choose this grant" for b in at.button)       # the ranking is still shown


def test_search_tab_warns_after_an_edit(env):
    at = start()
    at.session_state["sig_search"] = "x"            # a search made for another state of the profile
    at.run()
    assert any(STALE in w.value for w in at.tabs[2].warning)


def test_results_for_shows_the_profile_name_on_rank_and_draft(denv):
    at = chosen(start())
    draft_button(at).click().run()
    name = at.text_input(key="p_name").value
    assert name
    assert any(f"Results for: **{name}**" in m.value for m in at.tabs[3].markdown)
    assert any(f"Results for: **{name}**" in m.value for m in at.tabs[4].markdown)


# ---- 2. minimum profile ---------------------------------------------------------------------------------

def test_missing_for_search_unit():
    assert ps.missing_for_search({}) == ["mission", "region", "focus_areas", "amount"]
    ok = {"mission": "m", "region": "CATALUÑA", "focus_areas": ["a"], "annual_budget": 1000}
    assert ps.missing_for_search(ok) == []
    ok2 = {**ok, "annual_budget": 0, "funding_needs": {"amount": 5000}}
    assert ps.missing_for_search(ok2) == []
    assert ps.missing_for_search({**ok, "annual_budget": 0}) == ["amount"]
    assert ps.missing_for_search({**ok, "focus_areas": "  , "}) == ["focus_areas"]


def test_empty_profile_gets_one_checklist_and_no_search_or_rank_button(env):
    at = empty_app()
    at.session_state["result"] = (bdns.SearchResult(open_calls=[make_call(1, type="Concurrencia competitiva")], searched=1), ["x"], [])
    at.run()
    for tab in (at.tabs[2], at.tabs[3]):
        w = [w.value for w in tab.warning if "Before you search or rank" in w.value]
        assert len(w) == 1
        for item in ("Mission", "Region", "Focus areas", "Annual budget, or the amount you are looking for"):
            assert f"- {item}" in w[0]
    assert not any(b.label in ("Search", "Rank with AI") for b in at.button) and env.n_calls == 0


def test_filling_the_four_fields_removes_the_checklist(env):
    at = empty_app()
    at.text_area(key="p_mission").set_value("We support lonely older people").run()
    at.selectbox(key="p_region").select("CATALUÑA").run()
    at.text_input(key="p_focus").set_value("soledad").run()
    assert any("Annual budget" in w.value for w in at.tabs[2].warning) and "Mission" not in texts(at.tabs[2].warning)
    at.number_input(key="p_budget").set_value(50000).run()
    assert not any("Before you search or rank" in w.value for w in at.warning)
    assert any(b.label == "Search" for b in at.button)


def test_the_amount_sought_also_counts_as_the_amount(env):
    at = start()
    at.number_input(key="p_budget").set_value(0).run()
    assert any("Before you search or rank" in w.value for w in at.warning)
    at.number_input(key="n_amount").set_value(20000).run()
    assert not any("Before you search or rank" in w.value for w in at.warning)


def test_checklist_is_translated(env):
    at = empty_app()
    at.radio(key="ui_lang").set_value("es").run()
    assert not at.exception and any("Antes de buscar u ordenar" in w.value for w in at.tabs[2].warning)


def test_keyword_prompt_only_allows_topics_present_in_the_profile():
    p = kw_mod.SYSTEM_PROMPT
    assert "Only use topics that are actually present" in p and "do NOT add new themes" in p
    assert kw_mod.PROMPT_VERSION >= 3        # old cached suggestions (older prompt) are not reused


# ---- 3. Developer view ----------------------------------------------------------------------------------

def test_technical_details_are_hidden_by_default_and_shown_in_developer_view(denv):
    at = chosen(start())
    draft_button(at).click().run()
    assert at.checkbox(key="dev_view").value is False and len(at.tabs) == 5
    everything = texts(at.caption) + texts(at.info) + texts(at.markdown) + texts(at.warning)
    for hidden in ("claude-haiku", "claude-sonnet", "tokens", "Spending limits", "This run:", "AI model:", "AI key"):
        assert hidden not in everything, hidden
    at.checkbox(key="dev_view").check().run()
    assert len(at.tabs) == 6 and at.tabs[5].label == "Costs"
    assert "This run:" in texts(at.info)



# ---- 4. title and icon -----------------------------------------------------------------------------------

def test_no_magnifying_glass_in_title_or_page_icon():
    from pathlib import Path
    assert "🔎" not in Path(APP).read_text(encoding="utf-8")
    at = empty_app()
    assert [t.value for t in at.title] == ["Grant Finder"]


# ---- 5. Profile page ------------------------------------------------------------------------------------

def test_profile_page_has_two_clear_options_and_a_smaller_saved_profile_block(env):
    at = empty_app()
    md = texts(at.tabs[0].markdown)
    assert "**Upload a document about your NGO (PDF)**" in md and "**Fill in the form yourself**" in md
    assert at.tabs[0].expander[0].label == "Continue with a saved profile"
    assert at.selectbox(key="profile_to_load") is not None            # the saved-profile selector is inside the expander
    order = [e.label for e in at.tabs[0].expander]
    assert order == ["Continue with a saved profile"]


def test_online_json_upload_is_in_the_saved_profile_block(online_env=None):
    from pathlib import Path
    src = Path(APP).read_text(encoding="utf-8")
    block = src[src.index('st.expander(t("Continue with a saved profile"))'):src.index('st.text_input(doc_label("name"')]
    assert "Upload my profile (JSON)" in block and "Load a saved profile" in block


# ---- 6. cards -------------------------------------------------------------------------------------------

def test_smaller_grant_wording_and_nothing_is_hidden():
    from tests.test_gap_fit import R, eu
    wording = "Smaller than what you need: could cover part of it"
    text, level = gap_fit.size({"id": "X", "min_grant": None, "max_grant": 10000}, None, {"amount": 40000})
    assert wording in text and level == "warn"                          # shown, never hidden, and not green
    text, level = gap_fit.size(make_call(1, budget=1000), R)            # BDNS: the whole budget is below the gap
    assert wording in text and level == "warn"


def test_smaller_grant_text_is_translated():
    from i18n import t
    key = "Grant size per project: {range}. Smaller than what you need: could cover part of it (at most about {share} of {what}, {gap})."
    out = t(key, lang="es", range="hasta 10.000 €", share="25%", what="la cantidad que buscas", gap="40.000 €")
    assert "Menor de lo que necesitas: podría cubrir una parte" in out and "25%" in out


def test_bdns_to_call_keeps_the_instrument_and_cards_show_it(env):
    detail = {"codigoBDNS": "1", "descripcion": "x", "instrumentos": [{"descripcion": "SUBVENCIÓN Y ENTREGA DINERARIA SIN CONTRAPRESTACIÓN "}],
              "tipoConvocatoria": "Concurrencia competitiva"}
    from datetime import date
    call = bdns.to_call(detail, date(2026, 11, 26))
    assert call["instruments"] == ["SUBVENCIÓN Y ENTREGA DINERARIA SIN CONTRAPRESTACIÓN"]
    assert bdns.to_call({**detail, "instrumentos": None}, date(2026, 11, 26))["instruments"] == []
    at = start()
    at.session_state["result"] = (bdns.SearchResult(open_calls=[make_call(1, type="Concurrencia competitiva", instruments=call["instruments"]),
                                                                make_call(2, type="Concurrencia competitiva", instruments=["PRÉSTAMOS"])],
                                                   searched=2), ["x"], ["CATALUÑA"])
    at.run()
    md = texts(at.tabs[2].markdown)
    assert "**Funding instrument:** Grant" in md and "**Funding instrument:** Loan" in md
    rank_button(at).click().run()
    assert "**Funding instrument:** Grant" in texts(at.tabs[3].markdown)


def test_instrument_label_in_spanish(env):
    at = start()
    at.session_state["result"] = (bdns.SearchResult(open_calls=[make_call(1, type="Concurrencia competitiva", instruments=["PRÉSTAMO"])],
                                                   searched=1), ["x"], ["CATALUÑA"])
    at.radio(key="ui_lang").set_value("es").run()
    assert "**Instrumento de financiación:** Préstamo" in texts(at.tabs[2].markdown)
