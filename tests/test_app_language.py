"""Language switch (Streamlit AppTest): English by default, Spanish on request, per session; the draft language is separate."""
from datetime import date
from pathlib import Path

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

import cost_log
import drafting
import i18n
import profile_store as ps
import ranking
from sources import bdns
from tests.fakes import FakeClient, ids_in_request, make_response, ranking_json
from tests.test_ranking import bdns as make_call

APP = str(Path(__file__).resolve().parent.parent / "app.py")


LANG = {"code": "en"}


@pytest.fixture(autouse=True)
def shared_language(monkeypatch):
    """AppTest formats selectbox options in the test's own thread, which has no session. Inside the script the patched
    function reads the session like the real one and remembers the answer; in the test thread it returns that memory
    (the language of the last script run, which is what the page on screen was built with)."""
    LANG["code"] = "en"

    def current():
        from streamlit.runtime.scriptrunner import get_script_run_ctx
        if get_script_run_ctx() is not None:
            code = st.session_state.get("ui_lang", "en")
            LANG["code"] = code if code in i18n.LANGUAGES else "en"
        return LANG["code"]

    monkeypatch.setattr(i18n, "current", current)


def set_lang(at, code):
    at.radio(key="ui_lang").set_value(code).run()


@pytest.fixture
def env(monkeypatch, tmp_path):
    real = bdns.load_regions
    monkeypatch.setattr(bdns, "load_regions", lambda offline=False: real(offline=True))
    monkeypatch.setattr(bdns, "_get", lambda *a, **k: (_ for _ in ()).throw(bdns.BDNSError("blocked")))
    monkeypatch.setattr(ranking, "CACHE_DIR", tmp_path / "cache")
    monkeypatch.setattr(drafting, "CACHE_DIR", tmp_path / "dcache")
    monkeypatch.setattr(cost_log, "LOG_FILE", tmp_path / "log.jsonl")
    client = FakeClient(lambda req: make_response(ranking_json(ids_in_request(req), reason="Encaja con la misión.")))
    monkeypatch.setattr(ranking, "make_client", lambda: client)
    return client


def start(lang="en"):
    at = AppTest.from_file(APP, default_timeout=60).run()
    at.selectbox(key="profile_to_load").select(ps.EXAMPLE_SLUG).run()
    next(b for b in at.button if b.label == "Load").click().run()
    if lang != "en":
        set_lang(at, lang)
    calls = [make_call(i, end="2027-03-01", type="Concurrencia competitiva", text_start=None, text_end=None) for i in (1, 2)]
    at.session_state["result"] = (bdns.SearchResult(open_calls=calls, searched=2), ["discapacidad"], ["CATALUÑA"])
    return at.run()


def all_text(at) -> list[str]:
    out = []
    for group in (at.markdown, at.caption, at.info, at.warning, at.success, at.error, at.subheader, at.header, at.title):
        out += [e.value for e in group]
    out += [b.label for b in at.button] + [m.label for m in at.metric] + [t.label for t in at.tabs]
    return out


def test_english_is_the_default_and_advanced_settings_are_at_the_bottom_not_in_a_sidebar(env):
    at = start()
    assert at.radio(key="ui_lang").value == "en" and not at.exception
    assert [t.label for t in at.tabs][:3] == ["1 · Profile", "2 · Funding needs", "3 · Search"]
    assert [e.label for e in at.expander][-1] == "Advanced settings" and not at.sidebar.header
    assert "st.sidebar" not in Path(APP).read_text(encoding="utf-8").replace("no sidebar", "")


def test_switching_to_spanish_translates_tabs_cards_and_messages_without_a_crash(env):
    at = start("es")
    assert not at.exception and at.radio(key="ui_lang").value == "es"
    assert [t.label for t in at.tabs] == ["1 · Perfil", "2 · Necesidades de financiación", "3 · Búsqueda", "4 · Priorizar",
                                          "5 · Borrador"]
    assert [e.label for e in at.expander][-1] == "Ajustes avanzados"
    text = " ".join(all_text(at))
    for fragment in ("Encaje con tu necesidad de financiación", "convocatoria(s) abierta(s)", "Estimación: fecha límite + tu plazo de cobro; no es una garantía."):
        assert fragment in text, fragment
    assert "Funding gap fit" not in text and "open calls" not in text and "Official BDNS page" not in text


def test_spanish_gap_headline_and_dates(env):
    at = start("es")
    text = " ".join(all_text(at))
    assert "Necesitas unos" in text and "solicita antes del" in text
    assert any(m.value.endswith("€") for m in at.metric)      # Spanish money format: "17.849 €"


def test_language_is_per_session_and_can_be_switched_back(env):
    at = start("es")
    set_lang(at, "en")
    assert not at.exception and [t.label for t in at.tabs][0] == "1 · Profile"
    at2 = start()
    assert at2.radio(key="ui_lang").value == "en"


def test_rank_in_spanish_asks_the_ai_for_spanish_text_and_uses_a_separate_cache(env):
    at = start("es")
    next(b for b in at.button if b.label == "Priorizar con IA").click().run()
    assert not at.exception and env.n_calls == 1
    system = env.requests[0]["system"]
    assert "standard Spanish" in system
    assert any("Encaja con la misión." in m.value for m in at.markdown)
    # the same input in English is a different request: no Spanish line, and not served from the Spanish cache
    set_lang(at, "en")
    next(b for b in at.button if b.label == "Rank with AI").click().run()
    assert env.n_calls == 2 and "standard Spanish" not in env.requests[1]["system"]


def test_english_prompt_is_unchanged():
    system, _ = ranking.build_messages({"mission": "x"}, "gap", [], "en")
    assert system == ranking.SYSTEM_PROMPT
    assert ranking.cache_key("m", {}, "g", []) == ranking.cache_key("m", {}, "g", [], "en") != ranking.cache_key("m", {}, "g", [], "es")


def test_messages_from_code_follow_the_language_when_asked():
    assert i18n.t("Wrong password.", lang="es") == "Contraseña incorrecta."
    assert i18n.short_date(date(2027, 3, 3), "es") == "3 mar 2027" and i18n.short_date(date(2027, 3, 3), "en") == "3 Mar 2027"
    assert i18n.money(17849, "es") == "17.849 €" and i18n.money(17849, "en") == "€17,849"
    assert i18n.num(1234.5, 1, "es") == "1.234,5"


def test_draft_language_is_separate_from_the_page_language(env):
    assert drafting.default_language("BDNS") == "es" and drafting.default_language("EU") == "en"
    at = start("es")
    next(b for b in at.button if b.label == "Priorizar con IA").click().run()
    next(b for b in at.button if b.label == "Elegir esta subvención").click().run()
    sel = next(s for s in at.selectbox if s.label == "Idioma del borrador")
    assert sel.value == "es"
    set_lang(at, "en")
    sel = next(s for s in at.selectbox if s.label == "Language of the draft")
    assert sel.value == "es"            # the draft box did not follow the page language


def test_session_language_is_read_from_the_session(monkeypatch):
    """The real i18n.current(): the session's 'ui_lang' decides; outside Streamlit it is English."""
    import importlib
    real = importlib.reload(i18n)
    try:
        assert real.current() == "en"
        at = AppTest.from_file(APP, default_timeout=60).run()
        assert not at.exception
        at.session_state["ui_lang"] = "es"
        at.run()
        assert [t.label for t in at.tabs][0] == "1 · Perfil"
    finally:
        importlib.reload(i18n)
