"""App-level tests (Streamlit AppTest): profile loading, funding-gap display, privacy of the search keywords.
The network is blocked: regions come from the saved sample."""
import pytest
from pathlib import Path

from streamlit.testing.v1 import AppTest

import profile_store as ps
from sources import bdns

APP = str(Path(__file__).resolve().parent.parent / "app.py")


@pytest.fixture
def app(monkeypatch):
    real = bdns.load_regions
    monkeypatch.setattr(bdns, "load_regions", lambda offline=False: real(offline=True))

    def no_network(*a, **k):
        raise bdns.BDNSError("network blocked in tests")
    monkeypatch.setattr(bdns, "_get", no_network)
    return AppTest.from_file(APP, default_timeout=60).run()


def load_example(at):
    at.selectbox(key="profile_to_load").select(ps.EXAMPLE_SLUG).run()
    next(b for b in at.button if b.label == "Load").click().run()
    return at


def test_empty_start_asks_for_a_budget(app):
    assert not app.exception
    assert any("Enter the amount you are looking for" in i.value for i in app.info)


def test_example_profile_shows_need_and_apply_by_date(app):
    at = load_example(app)
    assert not at.exception
    text = " ".join(s.value for s in at.success)
    assert "You need about €" in text and "apply by" in text
    labels = [m.label for m in at.metric]
    assert "Funding gap (12 months)" in labels and "Apply by" in labels


def test_budget_without_funding_warns_to_apply_asap(app):
    app.number_input(key="p_budget").set_value(60000).run()
    assert not app.exception
    assert any("faster routes" in w.value for w in app.warning)


def test_lead_time_change_updates_result(app):
    at = load_example(app)
    at.number_input(key="p_lead").set_value(12).run()
    assert any("faster routes" in w.value for w in at.warning)


def test_loading_example_prefills_keywords_and_region_but_only_topics(app):
    at = load_example(app)
    kw = at.text_input(key="search_keywords").value
    assert kw == "discapacidad, inclusión social, infancia, juventud"
    assert at.multiselect(key="search_regions").value == ["CATALUÑA"]
    p = ps.load_profile(ps.EXAMPLE_SLUG)
    for private in (p["name"], str(int(p["annual_budget"])), p["mission"]):
        assert private not in kw


def test_fill_button_overwrites_only_on_click(app):
    at = load_example(app)
    at.text_input(key="search_keywords").set_value("my own words").run()
    assert at.text_input(key="search_keywords").value == "my own words"
    [b for b in at.button if b.label.startswith("Fill keywords")][0].click().run()
    assert at.text_input(key="search_keywords").value.startswith("discapacidad")


def test_saving_the_example_name_is_refused(app):
    at = load_example(app)
    at.text_input(key="save_name").set_value(ps.EXAMPLE_SLUG).run()
    [b for b in at.button if b.label == "Save profile"][0].click().run()
    assert any("cannot be overwritten" in e.value for e in at.error)
