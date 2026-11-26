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


# ---- 2.3 funding gap fix ---------------------------------------------------------------------------------------

import funding_gap as fg  # noqa: E402

TODAY = date(2026, 11, 26)


def test_need_is_the_amount_requested_not_the_whole_budget():
    r = fg.compute_gap(185_000, [], TODAY, 6, amount_requested=40_000, need_by=date(2027, 9, 30))
    assert r.source == "requested" and r.gap == 40_000                    # not 185,000
    assert r.apply_by == date(2027, 3, 30) and not r.too_close
    assert "€40,000 by 30 Sep 2027: apply by 30 Mar 2027" in fg.headline(r, "en")


def test_confirmed_funding_is_not_subtracted_from_an_explicit_request():
    g = [{"name": "x", "amount": 100_000, "start": "2026-01-01", "end": "2026-12-31"}]
    assert fg.compute_gap(185_000, g, TODAY, 6, amount_requested=40_000, need_by=date(2027, 9, 30)).gap == 40_000


def test_budget_is_used_only_when_no_amount_is_given():
    r = fg.compute_gap(185_000, [], TODAY, 6)
    assert r.source == "budget" and r.gap == 185_000
    assert fg.compute_gap(185_000, [], TODAY, 6, amount_requested=0).source == "budget"


def test_apply_by_is_the_need_date_minus_the_lead_time():
    r = fg.compute_gap(0, [], TODAY, 4, amount_requested=10_000, need_by=date(2027, 12, 31))
    assert r.apply_by == date(2027, 8, 31) and r.runs_out == date(2027, 12, 31)


def test_need_date_overrides_the_model_date_for_the_budget_case():
    r = fg.compute_gap(100_000, [], TODAY, 6, need_by=date(2027, 12, 1))
    assert r.runs_out == date(2027, 12, 1) and r.apply_by == date(2027, 6, 1)


def test_a_need_date_that_is_too_close_is_said_so_and_no_past_date_is_the_message():
    r = fg.compute_gap(0, [], TODAY, 6, amount_requested=25_000, need_by=date(2027, 2, 1))
    assert r.too_close and r.apply_by is None
    msg = fg.headline(r, "en")
    assert "too soon for a public grant" in msg and "faster routes" in msg and "apply by" not in msg.lower()
    assert "2026" not in msg                                              # the past apply-by date is not shown
    routes = " ".join(fg.faster_routes("en"))
    assert "Donations" in routes and "Emergency philanthropy" in routes and "Bridge financing" in routes


def test_amount_without_a_date_asks_for_the_date():
    r = fg.compute_gap(0, [], TODAY, 6, amount_requested=25_000)
    assert r.runs_out is None and r.apply_by is None and not r.too_close
    assert "Add the date you need the money by" in fg.headline(r, "en")


def test_no_amount_and_no_budget_asks_for_one():
    assert "Enter the amount" in fg.headline(fg.compute_gap(0, [], TODAY, 6), "en")


def test_a_date_in_the_past_counts_as_too_close():
    assert fg.compute_gap(0, [], TODAY, 6, amount_requested=5_000, need_by=date(2026, 10, 1)).too_close


def test_app_shows_the_amount_as_the_need_and_the_faster_routes_when_too_close(env):
    at = start()
    at.number_input(key="n_amount").set_value(40_000.0)
    at.session_state["n_need_by"] = date.today()
    at.run()
    need = at.tabs[1]
    assert any(m.label == "Amount you need" and m.value in ("€40,000",) for m in need.metric)
    assert any("too soon for a public grant" in w.value for w in need.warning)
    assert "Bridge financing" in texts(need.markdown)
    assert not any("already passed" in w.value or "As soon as possible" in str(m.value) for w in need.warning for m in need.metric)


def test_app_amount_and_date_give_an_apply_by_date(env):
    at = start()
    at.number_input(key="n_amount").set_value(40_000.0)
    at.session_state["n_need_by"] = date(date.today().year + 2, 6, 30)
    at.run()
    assert any(m.label == "Apply by" and m.value != "–" for m in at.tabs[1].metric)
    assert any("apply by" in s.value for s in at.tabs[1].success)
