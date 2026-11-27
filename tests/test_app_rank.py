"""Rank tab tests (Streamlit AppTest). A fake client replaces the API; the network is blocked."""
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

import cost_log
import profile_store as ps
import ranking
from sources import bdns
from tests.fakes import FakeClient, ids_in_request, make_response, ranking_json
from tests.test_ranking import bdns as make_call

APP = str(Path(__file__).resolve().parent.parent / "app.py")
PRIVACY = ("To rank, your mission, budget, focus areas, project idea and the funding you are looking for are sent to Claude (Anthropic). "
           "Your organisation name is not sent.")


@pytest.fixture
def env(monkeypatch, tmp_path):
    real = bdns.load_regions
    monkeypatch.setattr(bdns, "load_regions", lambda offline=False: real(offline=True))
    monkeypatch.setattr(bdns, "_get", lambda *a, **k: (_ for _ in ()).throw(bdns.BDNSError("blocked")))
    monkeypatch.setattr(ranking, "CACHE_DIR", tmp_path / "cache")
    monkeypatch.setattr(cost_log, "LOG_FILE", tmp_path / "log.jsonl")
    client = FakeClient(lambda req: make_response(ranking_json(ids_in_request(req), score=lambda i: 90 - i)))
    monkeypatch.setattr(ranking, "make_client", lambda: client)
    return client


def start(n_calls=3):
    at = AppTest.from_file(APP, default_timeout=60).run()
    at.selectbox(key="profile_to_load").select(ps.EXAMPLE_SLUG).run()
    next(b for b in at.button if b.label == "Load").click().run()
    calls = [make_call(i, type="Concurrencia competitiva")
             for i in range(n_calls)]
    at.session_state["result"] = (bdns.SearchResult(open_calls=calls, searched=n_calls), ["discapacidad"], ["CATALUÑA"])
    return at.run()


def rank_button(at):
    return next(b for b in at.button if b.label == "Rank with AI")


def test_no_api_call_without_a_click_even_across_reruns(env):
    at = start()
    at.run()
    at.run()
    assert not at.exception and env.n_calls == 0
    assert any(PRIVACY in c.value for c in at.caption)


def test_tab_without_search_results_asks_for_a_search(env):
    at = AppTest.from_file(APP, default_timeout=60).run()
    assert not at.exception
    assert any("Run a search" in i.value for i in at.info)
    assert not any(b.label == "Rank with AI" for b in at.button) and env.n_calls == 0


def test_click_calls_once_shows_results_cost_and_survives_reruns(env):
    at = start()
    rank_button(at).click().run()
    assert not at.exception and env.n_calls == 1
    assert not any("This run:" in i.value for i in at.info)       # tokens and costs: Developer view only
    at.checkbox(key="dev_view").check().run()
    assert any("This run:" in i.value and "tokens" in i.value for i in at.info)
    assert sum(b.label == "Choose this grant" for b in at.button) == 3
    at.run()                      # a rerun only displays the stored result
    assert env.n_calls == 1 and sum(b.label == "Choose this grant" for b in at.button) == 3


def test_second_click_uses_cache_and_force_pays_again(env):
    at = start()
    at.checkbox(key="dev_view").check().run()
    rank_button(at).click().run()
    rank_button(at).click().run()
    assert env.n_calls == 1 and any("From cache" in i.value for i in at.info)
    force = next(c for c in at.checkbox if c.label.startswith("Force"))
    force.check().run()
    rank_button(at).click().run()
    assert env.n_calls == 2


def test_choosing_a_grant_is_the_users_click(env):
    at = start()
    rank_button(at).click().run()
    assert "chosen_grant" not in at.session_state      # the AI never picks
    next(b for b in at.button if b.label == "Choose this grant").click().run()
    assert at.session_state["chosen_grant"].startswith("BDNS:")
    assert any("You chose" in s.value for s in at.success)


def test_only_20_calls_are_sent_from_the_app(env):
    at = start(n_calls=30)
    rank_button(at).click().run()
    assert len(ids_in_request(env.requests[0])) == 20
    assert any("top 20 of 30" in c.value for c in at.caption)


def test_api_error_is_shown_not_raised(env, monkeypatch):
    class Boom(Exception):
        status_code = 429
    env._reply = Boom("x")
    at = start()
    rank_button(at).click().run()
    assert not at.exception and any("rate limit" in e.value for e in at.error)


def test_missing_key_is_a_message_not_a_crash(env, monkeypatch):
    def no_key():
        raise ranking.RankingError("No API key found. Put ANTHROPIC_API_KEY in the .env file (see .env.example).")
    monkeypatch.setattr(ranking, "make_client", no_key)
    at = start()
    rank_button(at).click().run()
    assert not at.exception and any(".env" in e.value for e in at.error)


def test_unknown_points_are_shown_as_questions_on_each_card(env):
    env._reply = lambda req: make_response(ranking_json(
        ids_in_request(req), cofunding_needed="unknown", consortium_needed="unknown", grant_size_vs_budget="unknown"))
    at = start()
    rank_button(at).click().run()
    text = " ".join(m.value for m in at.markdown)
    assert text.count("Check in the call rules: is co-funding required") == 3
    assert text.count("Check in the call rules: do you need partners") == 3


def test_search_without_open_calls_says_so_on_the_rank_tab(env):
    at = AppTest.from_file(APP, default_timeout=60).run()
    at.session_state["result"] = (bdns.SearchResult(open_calls=[], searched=5), ["x"], ["CATALUÑA"])
    at.run()
    assert any("0 open calls" in i.value and "offline" in i.value for i in at.info)
    assert not any("Run a search in the Search tab first" in i.value for i in at.info)


def test_next_step_hint_appears_after_a_search_with_open_calls(env):
    at = start()
    assert any("go to **4 · Rank**" in i.value for i in at.info)


def test_profile_caption_is_accurate(env):
    at = AppTest.from_file(APP, default_timeout=60).run()
    text = " ".join(c.value for c in at.caption)
    assert "nothing here is sent" not in text
    assert "your organisation name is not" in text and "sent to Claude (Anthropic)" in text


# ---- Step E fixes: closing soon, EU label ---------------------------------------------------------

def _search_state(at, end_dates):
    from datetime import date
    calls = [make_call(i, end=d, type="Concurrencia competitiva") for i, d in enumerate(end_dates)]
    at.session_state["result"] = (bdns.SearchResult(open_calls=calls, searched=len(calls)), ["x"], ["CATALUÑA"])
    return at.run()


def test_search_cards_say_when_a_call_closes_and_warn_when_it_is_too_soon(env):
    from datetime import date, timedelta
    soon = (date.today() + timedelta(days=1)).isoformat()
    later = (date.today() + timedelta(days=60)).isoformat()
    at = _search_state(AppTest.from_file(APP, default_timeout=60).run(), [soon, later])
    assert not at.exception
    assert any("Closes tomorrow: probably too soon" in w.value for w in at.warning)
    assert any(c.value == "Closes in 60 days." for c in at.caption)


def test_rank_cards_show_the_closing_note_too(env):
    from datetime import date, timedelta
    at = start(1)
    at.session_state["result"][0].open_calls[0]["end_date"] = (date.today() + timedelta(days=3)).isoformat()
    at.run()
    rank_button(at).click().run()
    assert any("Closes in 3 days: probably too soon" in w.value for w in at.warning)


def test_eu_cards_do_not_say_keyword_match_no(env):
    from sources import eu_portal
    from tests.test_ranking import eu
    at = AppTest.from_file(APP, default_timeout=60).run()
    c1, c2 = eu(1), eu(2)
    c1["keyword_match"], c2["keyword_match"] = False, True
    for c in (c1, c2):
        c.update({"portal_status": "open", "type_of_action": "Grants"})
    at.session_state["eu_result"] = (eu_portal.EUResult(open_calls=[c1, c2], searched=2), ["x"])
    at.run()
    text = " ".join(m.value for m in at.markdown)
    assert not at.exception and "Keyword match" not in text
    assert "listed by NGO programme" in text and "matches" in text
