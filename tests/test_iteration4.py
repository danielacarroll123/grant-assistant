"""Iteration 4: year founded, eligibility check in the call rules, shortlist."""
import json
from datetime import date

import pytest
from streamlit.testing.v1 import AppTest

import profile_store as ps
from tests.test_app_rank import APP, env, rank_button, start  # noqa: F401


def texts(group):
    return " ".join(e.value for e in group)


# ---- 4.1 year founded ---------------------------------------------------------------------------------------

def test_year_founded_validation_roundtrip_and_old_profiles():
    assert ps.normalise({"year_founded": 2019})["year_founded"] == 2019
    assert ps.normalise({"year_founded": "2019"})["year_founded"] == 2019
    assert ps.normalise({"year_founded": 0})["year_founded"] is None and ps.normalise({"year_founded": ""})["year_founded"] is None
    assert ps.normalise({"mission": "x"})["year_founded"] is None                     # an old profile
    for bad in (1700, date.today().year + 1, "last year", 2019.5, True):
        with pytest.raises(ps.ProfileError):
            ps.normalise({"year_founded": bad})
    assert ps.loads(ps.dumps(ps.normalise({"year_founded": 2019})))["year_founded"] == 2019


def test_year_field_is_in_the_profile_form_and_saved(env, tmp_path, monkeypatch):
    monkeypatch.setattr(ps, "PROFILE_DIR", tmp_path / "profiles")
    at = AppTest.from_file(APP, default_timeout=60).run()
    assert any(n.key == "p_year" and n.label == "Year founded" for n in at.tabs[0].number_input)
    at.number_input(key="p_year").set_value(2018)
    at.text_input(key="p_name").set_value("Year NGO")
    at.text_input(key="save_name").set_value("yr").run()
    next(b for b in at.button if b.label == "Save profile").click().run()
    assert json.loads((tmp_path / "profiles" / "yr.json").read_text(encoding="utf-8"))["year_founded"] == 2018
    at2 = AppTest.from_file(APP, default_timeout=60).run()
    at2.selectbox(key="profile_to_load").select("yr").run()
    next(b for b in at2.button if b.label == "Load").click().run()
    assert at2.session_state["p_year"] == 2018


def test_year_label_in_spanish(env):
    at = AppTest.from_file(APP, default_timeout=60)
    at.session_state["ui_lang"] = "es"
    at.run()
    assert any(n.label == "Año de fundación" for n in at.number_input)
