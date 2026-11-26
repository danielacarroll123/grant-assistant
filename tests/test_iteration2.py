"""Iteration 2 (flow and funding needs): step 2 content, need date, gap fix, uses, exact co-funding."""
import json
from datetime import date

import pytest
from streamlit.testing.v1 import AppTest

import profile_store as ps
from tests.test_app_rank import APP, env, start  # noqa: F401


def texts(group):
    return " ".join(e.value for e in group)


# ---- 2.2 step 2 holds the funding needs, with the need date --------------------------------------------------

def test_funding_needs_moved_out_of_the_profile_step(env):
    at = start()
    profile_keys = {w.key for w in list(at.tabs[0].number_input) + list(at.tabs[0].selectbox) + list(at.tabs[0].text_input)
                    if w.key}
    assert not any(k.startswith("n_") for k in profile_keys)
    needs_keys = {w.key for w in list(at.tabs[1].number_input) + list(at.tabs[1].selectbox) + list(at.tabs[1].text_input) if w.key}
    assert {"n_amount", "n_partners", "n_note", "p_lead"} <= needs_keys
    assert "**What funding are you looking for?**" in texts(at.tabs[1].markdown)
    assert any(d.key == "n_need_by" for d in at.tabs[1].date_input)


def test_need_date_is_saved_and_loaded(env, tmp_path, monkeypatch):
    monkeypatch.setattr(ps, "PROFILE_DIR", tmp_path / "profiles")
    at = AppTest.from_file(APP, default_timeout=60).run()
    at.session_state["n_need_by"] = date(2027, 6, 30)
    at.text_input(key="p_name").set_value("Need date NGO")
    at.text_input(key="save_name").set_value("nd").run()
    next(b for b in at.button if b.label == "Save profile").click().run()
    saved = json.loads((tmp_path / "profiles" / "nd.json").read_text(encoding="utf-8"))
    assert saved["funding_needs"]["need_by"] == "2027-06-30"
    assert ps.load_profile("nd")["funding_needs"]["need_by"] == "2027-06-30"


def test_need_date_validation():
    assert ps.normalise_needs({"need_by": "2027-06-30"})["need_by"] == "2027-06-30"
    assert ps.normalise_needs({"need_by": "30/06/2027"})["need_by"] == "2027-06-30"
    assert ps.normalise_needs({"need_by": ""})["need_by"] is None
    with pytest.raises(ps.ProfileError):
        ps.normalise_needs({"need_by": "soon"})
    assert ps.loads(json.dumps({"mission": "x"}))["funding_needs"]["need_by"] is None      # an old profile still loads
