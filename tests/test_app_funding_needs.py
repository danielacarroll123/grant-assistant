"""'What funding are you looking for?' in the app (Streamlit AppTest): form, saving, old profiles, cards, privacy line."""
import json
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

import cost_log
import profile_store as ps
import ranking
from sources import bdns, eu_portal
from tests.fakes import FakeClient, ids_in_request, make_response, ranking_json
from tests.test_ranking import bdns as make_call, eu as make_eu

APP = str(Path(__file__).resolve().parent.parent / "app.py")


@pytest.fixture
def env(monkeypatch, tmp_path):
    real = bdns.load_regions
    monkeypatch.setattr(bdns, "load_regions", lambda offline=False: real(offline=True))
    monkeypatch.setattr(bdns, "_get", lambda *a, **k: (_ for _ in ()).throw(bdns.BDNSError("blocked")))
    monkeypatch.setattr(ps, "PROFILE_DIR", tmp_path / "profiles")
    monkeypatch.setattr(ranking, "CACHE_DIR", tmp_path / "cache")
    monkeypatch.setattr(cost_log, "LOG_FILE", tmp_path / "log.jsonl")
    client = FakeClient(lambda req: make_response(ranking_json(ids_in_request(req))))
    monkeypatch.setattr(ranking, "make_client", lambda: client)
    (tmp_path / "profiles").mkdir()
    ex = (Path(ps.__file__).parent / "data" / "profiles" / f"{ps.EXAMPLE_SLUG}.json").read_text(encoding="utf-8")
    (tmp_path / "profiles" / f"{ps.EXAMPLE_SLUG}.json").write_text(ex, encoding="utf-8")
    return tmp_path


def start(env):
    at = AppTest.from_file(APP, default_timeout=60).run()
    at.selectbox(key="profile_to_load").select(ps.EXAMPLE_SLUG).run()
    next(b for b in at.button if b.label == "Load").click().run()
    return at


def test_form_has_the_section_with_defaults_and_old_profiles_load(env):
    at = start(env)
    assert not at.exception
    assert (at.session_state["n_type"], at.session_state["n_amount"], at.session_state["n_cofund"],
            at.session_state["n_partners"], at.session_state["n_note"]) == ("open", 0.0, "none", "maybe", "")
    assert any(m.value == "**What funding are you looking for?**" for m in at.markdown)


def test_choices_are_saved_in_the_profile_json_and_load_again(env):
    at = start(env)
    at.selectbox(key="n_type").select("running")
    at.number_input(key="n_amount").set_value(30000.0)
    at.selectbox(key="n_cofund").select("25")
    at.selectbox(key="n_partners").select("no")
    at.text_input(key="n_note").set_value("core staff")
    at.text_input(key="save_name").set_value("mine").run()
    next(b for b in at.button if b.label == "Save profile").click().run()
    saved = json.loads((env / "profiles" / "mine.json").read_text(encoding="utf-8"))
    assert saved["funding_needs"] == {"type": "running", "amount": 30000.0, "need_by": None, "cofunding": "25", "partners": "no", "note": "core staff"}
    at2 = AppTest.from_file(APP, default_timeout=60).run()
    at2.selectbox(key="profile_to_load").select("mine").run()
    next(b for b in at2.button if b.label == "Load").click().run()
    assert at2.session_state["n_type"] == "running" and at2.session_state["n_partners"] == "no" and at2.session_state["n_amount"] == 30000.0


def test_amount_above_the_gap_gets_a_note_on_the_form_only(env):
    at = start(env)
    at.number_input(key="n_amount").set_value(500000.0).run()
    assert any("more than your funding gap" in c.value for c in at.caption)
    at.session_state["result"] = (bdns.SearchResult(open_calls=[make_call(1, type="Concurrencia competitiva", text_start=None, text_end=None)], searched=1), ["x"], [])
    at.run()
    cards = [m.value for m in at.markdown if m.value.startswith("**Funding gap fit**")]
    assert cards and not any("more than your funding gap" in c for c in cards)


def test_eu_card_warns_when_the_ngo_does_not_want_partners(env):
    at = start(env)
    c = make_eu(1)
    c.update(keyword_match=False, type_of_action="Grants", portal_status="Open", programme="CERV", min_grant=None, max_grant=50000)
    at.session_state["eu_result"] = (eu_portal.EUResult(open_calls=[c], searched=1), ["x"])
    at.run()
    assert not any("do not want partners" in m.value for m in at.markdown)
    at.selectbox(key="n_partners").select("no").run()
    assert any("EU calls usually need partners from several countries, and you said you do not want partners." in m.value
               for m in at.markdown)


def test_card_size_line_uses_the_amount_sought(env):
    at = start(env)
    c = make_eu(1)
    c.update(keyword_match=False, type_of_action="Grants", portal_status="Open", programme="CERV", min_grant=None, max_grant=20000)
    at.session_state["eu_result"] = (eu_portal.EUResult(open_calls=[c], searched=1), ["x"])
    at.number_input(key="n_amount").set_value(80000.0).run()
    assert any("the amount you are seeking" in m.value for m in at.markdown)


def test_ranking_sends_the_choices_and_the_privacy_line_says_so(env):
    at = start(env)
    at.selectbox(key="n_type").select("project")
    at.selectbox(key="n_partners").select("no").run()
    calls = [make_call(i, type="Concurrencia competitiva", text_start=None, text_end=None) for i in (1, 2)]
    at.session_state["result"] = (bdns.SearchResult(open_calls=calls, searched=2), ["x"], [])
    at.run()
    assert any("the funding you are looking for are sent to Claude" in c.value for c in at.caption)
    next(b for b in at.button if b.label == "Rank with AI").click().run()
    client = ranking.make_client()
    sent = client.requests[0]["messages"][0]["content"]
    assert '"funding_sought"' in sent and "a specific project" in sent and '"open_to_partners_or_a_consortium": "no"' in sent


def test_spanish_labels(env):
    at = start(env)
    at.radio(key="ui_lang").set_value("es").run()
    labels = [s.label for s in at.selectbox] + [n.label for n in at.number_input]
    assert "Tipo de financiación" in labels and "Cantidad que buscas (€)" in labels
