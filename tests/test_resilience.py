"""Connection check, fallbacks and the crash safety net (Step E). Network and API are faked."""
import logging

import pytest
import requests
from streamlit.testing.v1 import AppTest

import profile_store as ps
import ranking
from sources import bdns, eu_portal
from tests.test_app_rank import APP, env, rank_button, start  # noqa: F401


# ---- ping ----------------------------------------------------------------------------------------

class Resp:
    def __init__(self, data=None, status=200):
        self._d, self.status_code = data, status

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(response=self)

    def json(self):
        if self._d is None:
            raise ValueError("no json")
        return self._d


@pytest.mark.parametrize("mod,verb,good", [(bdns, "get", []), (eu_portal, "post", {"results": []})])
def test_ping_ok_and_every_failure_has_a_readable_message(monkeypatch, mod, verb, good):
    monkeypatch.setattr(requests, verb, lambda *a, **k: Resp(good))
    ok, msg, secs = mod.ping()
    assert ok and "answers" in msg and secs >= 0
    for exc, text in ((requests.Timeout(), "did not answer in time"), (requests.ConnectionError(), "Could not reach")):
        def boom(*a, **k):
            raise exc
        monkeypatch.setattr(requests, verb, boom)
        ok, msg, _ = mod.ping()
        assert not ok and text in msg
    monkeypatch.setattr(requests, verb, lambda *a, **k: Resp(good, status=503))
    ok, msg, _ = mod.ping()
    assert not ok and "HTTP 503" in msg
    monkeypatch.setattr(requests, verb, lambda *a, **k: Resp(None))
    assert not mod.ping()[0]


def test_eu_ping_rejects_an_unexpected_answer(monkeypatch):
    monkeypatch.setattr(requests, "post", lambda *a, **k: Resp({"oops": 1}))
    ok, msg, _ = eu_portal.ping()
    assert not ok and "unexpected" in msg


# ---- connection check in the app ---------------------------------------------------------------------

def test_connection_check_reports_each_service_and_offers_the_sample(env, monkeypatch):
    monkeypatch.setattr(bdns, "ping", lambda: (True, "BDNS answers.", 0.4))
    monkeypatch.setattr(eu_portal, "ping", lambda: (False, "The EU portal did not answer in time.", 8.0))
    at = AppTest.from_file(APP, default_timeout=60).run()
    next(b for b in at.button if b.label == "Check connections").click().run()
    assert not at.exception
    assert any("BDNS (Spanish grants): BDNS answers." in s.value for s in at.success)
    assert any("did not answer in time" in e.value for e in at.error)
    next(b for b in at.button if b.label == "Use the saved sample data").click().run()
    assert at.checkbox(key="offline_mode").value is True


def test_connection_check_when_all_is_well_shows_no_warning(env, monkeypatch):
    monkeypatch.setattr(bdns, "ping", lambda: (True, "BDNS answers.", 0.1))
    monkeypatch.setattr(eu_portal, "ping", lambda: (True, "The EU portal answers.", 0.2))
    at = AppTest.from_file(APP, default_timeout=60).run()
    next(b for b in at.button if b.label == "Check connections").click().run()
    assert len(at.success) >= 2 and not any("not reachable" in i.value for i in at.info)


def test_advanced_settings_say_whether_the_ai_key_is_there(env, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "x")
    at = AppTest.from_file(APP, default_timeout=60).run()
    assert not any("AI key" in c.value for c in at.caption)       # Developer view only
    at.checkbox(key="dev_view").check().run()
    assert any("AI key: found" in c.value and "claude-haiku-5-5" in c.value for c in at.caption)
    monkeypatch.delenv("ANTHROPIC_API_KEY")
    at = AppTest.from_file(APP, default_timeout=60).run()
    at.checkbox(key="dev_view").check().run()
    assert any("AI key: NOT found" in c.value for c in at.caption)


def test_invalid_ai_model_setting_is_a_message_not_a_crash(env, monkeypatch):
    monkeypatch.setenv("AI_MODEL", "claude-nonsense")
    at = start()
    at.checkbox(key="dev_view").check().run()
    assert not at.exception and any("invalid AI_MODEL" in c.value for c in at.caption)


# ---- search failures: clear message + the sample as fallback ----------------------------------------------

def test_bdns_search_failure_is_a_message_with_a_sample_button(env, monkeypatch):
    def down(*a, **k):
        raise bdns.BDNSError("BDNS did not answer in time. Try again in a moment.")
    monkeypatch.setattr(bdns, "find_calls", down)
    at = start()
    next(b for b in at.button if b.label == "Search").click().run()
    assert not at.exception and any("Search failed: BDNS did not answer" in e.value for e in at.error)
    next(b for b in at.button if b.label == "Use the saved sample data instead").click().run()
    assert at.checkbox(key="offline_mode").value is True


def test_eu_search_failure_keeps_spanish_results_and_offers_the_sample(env, monkeypatch):
    monkeypatch.setattr(bdns, "find_calls", lambda *a, **k: bdns.SearchResult(searched=0))
    def down(*a, **k):
        raise eu_portal.EUPortalError("The EU portal did not answer in time.")
    monkeypatch.setattr(eu_portal, "find_calls", down)
    at = start()
    next(t for t in at.text_input if t.label.startswith("EU portal keywords")).set_value("social inclusion")
    next(b for b in at.button if b.label == "Search").click().run()
    assert not at.exception and any("EU search failed" in e.value for e in at.error)
    assert any(b.label == "Use the saved sample data instead" for b in at.button)


# ---- the safety net ------------------------------------------------------------------------------------------

def test_unexpected_error_in_a_tab_becomes_a_plain_message_and_the_key_stays_out_of_the_log(env, monkeypatch, caplog):
    def boom(*a, **k):
        raise RuntimeError("secret detail sk-ant-api03-ABCDEF123")
    at = start()
    monkeypatch.setattr(ps, "normalise", boom)          # after loading the example: only the Rank handler fails
    with caplog.at_level(logging.ERROR, logger="grant_finder"):
        rank_button(at).click().run()
    assert not at.exception
    assert any("Something went wrong in the Rank step (RuntimeError)" in e.value for e in at.error)
    assert "ABCDEF123" not in " ".join(e.value for e in at.error) and "ABCDEF123" not in caplog.text
    assert "Unexpected error in the Rank step" in caplog.text


def test_the_rest_of_the_page_still_works_after_a_tab_failed(env, monkeypatch):
    at = start()
    monkeypatch.setattr(ps, "normalise", lambda *a, **k: (_ for _ in ()).throw(ValueError("x")))
    rank_button(at).click().run()
    assert len(at.tabs) == 5 and any(b.label == "Search" for b in at.button)    # the other tabs are intact
    assert any(b.label == "Rank with AI" for b in at.button)                    # and this one is still usable


def test_an_error_inside_a_button_callback_is_a_message_too(env, monkeypatch, caplog):
    def boom(slug):
        raise RuntimeError("detail sk-ant-api03-ZZZ999")
    monkeypatch.setattr(ps, "load_profile", boom)
    at = AppTest.from_file(APP, default_timeout=60).run()
    at.selectbox(key="profile_to_load").select(ps.EXAMPLE_SLUG).run()
    with caplog.at_level(logging.ERROR, logger="grant_finder"):
        next(b for b in at.button if b.label == "Load").click().run()
    assert not at.exception
    assert any("Something went wrong (RuntimeError)" in e.value for e in at.error)
    assert "ZZZ999" not in caplog.text and "ZZZ999" not in " ".join(e.value for e in at.error)


def test_streamlit_rerun_signals_pass_through_the_net(env, monkeypatch):
    import streamlit as st
    monkeypatch.setattr(ranking, "rank", lambda *a, **k: st.rerun())
    at = start()
    rank_button(at).click().run()
    assert not at.exception and not any("Something went wrong" in e.value for e in at.error)


# ---- Costs tab -----------------------------------------------------------------------------------------------

def tables_text(at):
    return " ".join(t.value.to_string() for t in at.table)


def test_costs_tab_with_no_runs_is_not_empty_or_broken(env):
    at = AppTest.from_file(APP, default_timeout=60).run()
    assert len(at.tabs) == 5                                       # the Costs tab is Developer view only
    at.checkbox(key="dev_view").check().run()
    assert not at.exception and len(at.tabs) == 6
    txt = tables_text(at)
    assert "3 · Search" in txt and "0.0000 (free)" in txt and "4 · Rank" in txt and "5 · Draft" in txt
    assert not any(m.label.startswith("Average cost") for m in at.metric)
    assert any(b.proto.label == "Download the run log (CSV)" for b in at.get("download_button"))


def test_costs_tab_shows_per_step_totals_and_cost_per_task_after_runs(env):
    at = start()
    at.checkbox(key="dev_view").check().run()
    rank_button(at).click().run()
    txt = tables_text(at)
    assert "4 · Rank" in txt and "Billed runs" in txt
    import cost_log
    s = cost_log.by_step()["ranking"]
    assert s["billed_runs"] == 1 and f"{s['avg_usd']:.4f}" in txt
    assert not at.exception
