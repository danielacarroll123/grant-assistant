"""Funding gap on the cards and the sort choices (Streamlit AppTest). No AI call in any of these."""
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

import cost_log
import gap_fit
import profile_store as ps
import ranking
from sources import bdns
from tests.fakes import FakeClient, ids_in_request, make_response, ranking_json
from tests.test_ranking import bdns as make_call

APP = str(Path(__file__).resolve().parent.parent / "app.py")


@pytest.fixture
def env(monkeypatch, tmp_path):
    real = bdns.load_regions
    monkeypatch.setattr(bdns, "load_regions", lambda offline=False: real(offline=True))
    monkeypatch.setattr(bdns, "_get", lambda *a, **k: (_ for _ in ()).throw(bdns.BDNSError("blocked")))
    monkeypatch.setattr(ranking, "CACHE_DIR", tmp_path / "cache")
    monkeypatch.setattr(cost_log, "LOG_FILE", tmp_path / "log.jsonl")
    # the call with the earliest deadline gets the lowest AI score
    client = FakeClient(lambda req: make_response(ranking_json(ids_in_request(req), score=lambda i: (50, 90, 70)[i % 3])))
    monkeypatch.setattr(ranking, "make_client", lambda: client)
    return client


def start(load_profile=True, ends=("2027-03-01", "2027-01-10", "2027-02-01")):
    at = AppTest.from_file(APP, default_timeout=60).run()
    if load_profile:
        at.selectbox(key="profile_to_load").select(ps.EXAMPLE_SLUG).run()
        next(b for b in at.button if b.label == "Load").click().run()
    calls = [make_call(i, end=e, type="Concurrencia competitiva", text_start=None, text_end=None) for i, e in enumerate(ends, 1)]
    at.session_state["result"] = (bdns.SearchResult(open_calls=calls, searched=3, queries=["discapacidad", "discapacitat"]), ["discapacidad"], ["CATALUÑA"])
    return at.run()


def codes(at):
    """The BDNS codes of the cards in the order shown (each card has a 'BDNS 100x' caption)."""
    return [c.value.split()[1] for c in at.caption if c.value.startswith("BDNS 100")]


def test_cards_show_the_gap_fit_block_and_the_fixed_estimate_line(env):
    at = start()
    assert not at.exception
    blocks = [m.value for m in at.markdown if m.value.startswith("**Funding gap fit**")]
    assert len(blocks) == 3
    assert all(("in time" in b or "uncovered month" in b) and "check the rules" in b for b in blocks)
    assert sum(c.value == gap_fit.ESTIMATE_LINE for c in at.caption) == 3
    assert env.n_calls == 0


def test_no_block_before_the_gap_is_calculated(env):
    at = start(load_profile=False)
    assert not at.exception
    assert not any(m.value.startswith("**Funding gap fit**") for m in at.markdown)


def test_search_default_is_earliest_deadline_and_sorting_makes_no_api_call(env):
    at = start()
    assert at.selectbox(key="search_sort").value == gap_fit.SORT_DEADLINE
    assert codes(at) == ["1002", "1003", "1001"]
    at.selectbox(key="search_sort").select(gap_fit.SORT_TIMING).run()
    assert not at.exception and sorted(codes(at)) == ["1001", "1002", "1003"] and env.n_calls == 0


def test_rank_default_is_best_fit_then_sort_changes_order_without_a_new_run(env):
    at = start()
    next(b for b in at.button if b.label == "Rank with AI").click().run()
    assert env.n_calls == 1 and at.selectbox(key="rank_sort").value == gap_fit.SORT_FIT
    fit_order = [c for c in codes(at)][-3:]
    assert fit_order == ["1003", "1001", "1002"]                      # AI scores 90, 70, 50
    at.selectbox(key="rank_sort").select(gap_fit.SORT_DEADLINE).run()
    assert not at.exception and env.n_calls == 1
    assert [c for c in codes(at)][-3:] == ["1002", "1003", "1001"]
    at.selectbox(key="rank_sort").select(gap_fit.SORT_TIMING).run()
    assert not at.exception and env.n_calls == 1


def test_card_closing_today_is_a_warning_not_green_and_heading_has_no_keywords(env):
    from datetime import date
    at = start(ends=(date.today().isoformat(), "2027-03-01", "2027-01-10"))
    assert not at.exception
    blocks = [m.value for m in at.markdown if m.value.startswith("**Funding gap fit**")]
    soon = [b for b in blocks if "too soon" in b]
    assert len(soon) == 1 and "🟢 Money" not in soon[0] and soon[0].split("\n")[1].startswith("🟠")
    heads = [s.value for s in at.subheader]
    assert "3 open calls" in heads and not any("discapacidad" in h for h in heads)
    ex = next(e for e in at.expander if "searches were run" in e.label)
    assert any("Keywords:" in m.value and "discapacidad" in m.value for m in ex.markdown)
    at.selectbox(key="search_sort").select(gap_fit.SORT_TIMING).run()
    assert codes(at)[-1] == "1001"                                   # the one closing today is last
