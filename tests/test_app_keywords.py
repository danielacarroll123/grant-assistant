"""Search tab: 'Suggest keywords' button (Streamlit AppTest). Fake client, network blocked, no real API."""
import json
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

import cost_log
import keywords as kw
import profile_store as ps
import ranking
from sources import bdns
from tests.fakes import FakeClient, make_response

APP = str(Path(__file__).resolve().parent.parent / "app.py")
BTN = "Suggest keywords from my profile (AI)"


@pytest.fixture
def env(monkeypatch, tmp_path):
    real = bdns.load_regions
    monkeypatch.setattr(bdns, "load_regions", lambda offline=False: real(offline=True))
    monkeypatch.setattr(bdns, "_get", lambda *a, **k: (_ for _ in ()).throw(bdns.BDNSError("blocked")))
    monkeypatch.setattr(kw, "CACHE_DIR", tmp_path / "cache")
    monkeypatch.setattr(cost_log, "LOG_FILE", tmp_path / "log.jsonl")
    client = FakeClient(make_response(json.dumps({"bdns_es": ["discapacidad", "inclusión social"], "bdns_ca": ["discapacitat"],
                                                  "eu": ["disability inclusion", "inclusive sport"]}), 400, 60))
    monkeypatch.setattr(ranking, "make_client", lambda: client)
    return client


def start():
    at = AppTest.from_file(APP, default_timeout=60).run()
    at.selectbox(key="profile_to_load").select(ps.EXAMPLE_SLUG).run()
    next(b for b in at.button if b.label == "Load").click().run()
    return at


def button(at):
    return next(b for b in at.button if b.label == BTN)


def test_no_call_without_click_then_one_click_fills_both_boxes(env):
    at = start()
    at.run()
    assert not at.exception and env.n_calls == 0
    button(at).click().run()
    assert not at.exception and env.n_calls == 1
    assert at.text_input(key="search_keywords").value == "discapacidad, inclusión social, discapacitat"
    assert at.text_input(key="search_eu_keywords").value == "disability inclusion, inclusive sport"
    assert not any("Suggestion" in i.value for i in at.info)       # cost line: Developer view only
    at.checkbox(key="dev_view").check().run()
    assert any("Suggestion" in i.value and "claude-haiku-5-5" in i.value for i in at.info)
    at.run()
    assert env.n_calls == 1                       # reruns never call the API


def test_user_can_edit_and_the_exact_words_are_shown(env):
    at = start()
    button(at).click().run()
    at.text_input(key="search_keywords").set_value("infancia, , Infancia").run()
    text = " ".join(c.value for c in at.caption)
    assert "Exactly these words will be sent" in text and "`infancia`" in text
    assert text.count("`infancia`") == 1 and "`disability inclusion`" in text


def test_second_click_is_cached_and_costs_tab_has_a_keywords_row(env):
    at = start()
    at.checkbox(key="dev_view").check().run()
    button(at).click().run()
    button(at).click().run()
    assert env.n_calls == 1 and any("From cache" in i.value for i in at.info)
    rows = [r for t in at.table for r in t.value.to_dict("records")] if at.table else []
    assert any("Suggest keywords" in str(r.get("Step")) for r in rows)


def test_api_error_is_a_message_not_a_crash(env):
    class Boom(Exception):
        status_code = 429
    env._reply = Boom("x")
    at = start()
    button(at).click().run()
    assert not at.exception and any("busy" in e.value for e in at.error)
    assert at.text_input(key="search_eu_keywords").value == ""


def test_empty_profile_asks_for_text_and_makes_no_call(env):
    at = AppTest.from_file(APP, default_timeout=60).run()
    button(at).click().run()
    assert not at.exception and env.n_calls == 0 and any("Fill in" in e.value for e in at.error)


def test_costs_tab_tables_convert_to_arrow_without_streamlit_repairing_them(env, caplog):
    """The browser log showed 'ArrowTypeError ... column Billed runs' (a column mixing '-' and numbers). Streamlit
    repairs such a table itself and logs it, so the finished table looks fine: the test looks for that log line."""
    import logging
    with caplog.at_level(logging.INFO):
        at = start()
        at.checkbox(key="dev_view").check().run()
        button(at).click().run()
    assert at.table and not at.exception
    assert not [r for r in caplog.records if "Arrow" in r.getMessage()], "a table column mixes types"


def test_search_settings_are_in_the_search_tab_and_there_is_no_sidebar(env):
    at = start()
    assert not at.sidebar.checkbox and not at.sidebar.multiselect and not at.sidebar.button and not at.sidebar.header
    assert at.checkbox(key="offline_mode") is not None and at.checkbox(key="dev_view") is not None   # Advanced settings, bottom of the page
    assert at.tabs[2].expander[0].label.startswith("Search settings")
    assert at.multiselect(key="search_regions").value == ["CATALUÑA"]     # pre-filled from the profile
