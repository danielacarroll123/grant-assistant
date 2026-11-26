"""Draft tab tests (Streamlit AppTest). Fake client, rules text faked, network blocked."""
import json

import pytest

import drafting as dr
from sources import rules_text as rt
from tests.fakes import ids_in_request, make_response, ranking_json
from tests.test_app_rank import APP, env, rank_button, start  # noqa: F401 (fixtures/helpers)
from tests.test_drafting import SECS

RULES = rt.RulesText(text="Requisitos: entidades sin ánimo de lucro.", read_rules=True, doc_name="bases.pdf",
                     documents=["Convocatoria"])


@pytest.fixture
def denv(env, monkeypatch):
    def dispatch(req):
        if "<call_facts>" in req["messages"][0]["content"]:
            return make_response(json.dumps({"sections": SECS, "questions": ["Is co-funding required?"]}))
        return make_response(ranking_json(ids_in_request(req), score=lambda i: 90 - i))
    env._reply = dispatch
    monkeypatch.setattr(rt, "get_rules", lambda item, language="es", offline=False: RULES)
    return env


@pytest.fixture(autouse=True)
def tmp_draft_cache(monkeypatch, tmp_path):
    monkeypatch.setattr(dr, "CACHE_DIR", tmp_path / "dcache")


def chosen(at):
    rank_button(at).click().run()
    next(b for b in at.button if b.label == "Choose this grant").click().run()
    return at


def draft_button(at):
    return next(b for b in at.button if b.label == "Write draft")


def draft_calls(client):
    return sum("<call_facts>" in r["messages"][0]["content"] for r in client.requests)


def test_no_grant_chosen_says_so(denv):
    at = start()
    assert any("No grant chosen yet" in i.value for i in at.info)
    assert not any(b.label == "Write draft" for b in at.button)


def test_choosing_shows_the_tab_but_does_not_call_the_api(denv):
    at = chosen(start())
    at.run()
    assert not at.exception and draft_calls(denv) == 0
    assert any(b.label == "Write draft" for b in at.button)
    assert any("sent to Claude (Anthropic)" in c.value and "organisation name is not sent" in c.value for c in at.caption)


def test_click_writes_an_editable_draft_with_disclaimer_questions_and_downloads(denv):
    at = chosen(start())
    draft_button(at).click().run()
    assert not at.exception and draft_calls(denv) == 1
    areas = [t for t in at.text_area if t.key and t.key.startswith("draft_BDNS")]
    assert len(areas) == 5 and areas[0].value == SECS["summary"]
    assert any("never submits" in w.value for w in at.warning)
    assert not any("This run:" in i.value for i in at.info)       # technical details are hidden by default
    at.checkbox(key="dev_view").check().run()
    assert any("This run:" in i.value for i in at.info)
    md = " ".join(m.value for m in at.markdown)
    assert "Questions before you submit" in md and "**From the call rules**" in md and "co-funding" in md
    assert "**Checks before submitting**" in md
    assert sorted(b.proto.label for b in at.get("download_button") if b.proto.label.startswith("Download .")) == ["Download .md", "Download .txt"]
    at.run()
    assert draft_calls(denv) == 1                                   # rerun only displays


def test_language_defaults_and_choice(denv):
    at = chosen(start())
    sel = next(s for s in at.selectbox if s.key and s.key.startswith("draft_lang_"))
    assert sel.value == "es"
    sel.select("ca").run()
    draft_button(at).click().run()
    sys_prompt = next(r["system"] for r in denv.requests if "<call_facts>" in r["messages"][0]["content"])
    assert "Write the whole draft in Catalan" in sys_prompt


def test_editing_then_writing_again_needs_confirmation(denv):
    at = chosen(start())
    draft_button(at).click().run()
    area = next(t for t in at.text_area if t.key.endswith("_summary"))
    area.set_value("My own summary").run()
    draft_button(at).click().run()
    assert any("Replace my edits" in w.value for w in at.warning)
    assert next(t for t in at.text_area if t.key.endswith("_summary")).value == "My own summary"
    next(c for c in at.checkbox if c.label.startswith("Replace my edits")).check().run()
    draft_button(at).click().run()
    assert next(t for t in at.text_area if t.key.endswith("_summary")).value == SECS["summary"]
    assert draft_calls(denv) == 1                                    # same input: answer came from the cache


def test_unmarked_numbers_in_edited_text_warn_but_are_not_rewritten(denv):
    at = chosen(start())
    draft_button(at).click().run()
    next(t for t in at.text_area if t.key.endswith("_impact")).set_value("We helped 900 families.").run()
    assert any("not marked" in w.value for w in at.warning)
    assert next(t for t in at.text_area if t.key.endswith("_impact")).value == "We helped 900 families."


def test_error_is_shown_not_raised(denv):
    class Boom(Exception):
        status_code = 429
    at = chosen(start())
    denv._reply = Boom("x")
    draft_button(at).click().run()
    assert not at.exception and any("rate limit" in e.value for e in at.error)


def test_partial_rules_show_only_the_note_not_a_contradicting_success_banner(denv, monkeypatch):
    partial = rt.RulesText(text="Conditions: NGOs.", read_rules=True,
                           notes=["Only the conditions published in the portal were read, not the full call document."])
    monkeypatch.setattr(rt, "get_rules", lambda item, language="es", offline=False: partial)
    at = chosen(start())
    draft_button(at).click().run()
    assert any("Only the conditions published in the portal were read" in w.value for w in at.warning)
    assert not any("rules text was read for this draft" in s.value for s in at.success)


def test_fully_read_rules_show_the_success_banner_and_no_note(denv):
    at = chosen(start())
    draft_button(at).click().run()
    assert any("rules text was read for this draft" in s.value for s in at.success)
    assert not any("Only the" in w.value for w in at.warning)
