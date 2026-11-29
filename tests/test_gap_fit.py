"""Tests for gap_fit.py: funding gap on the cards (pure code, no AI)."""
from datetime import date

import funding_gap as fg
import gap_fit as gf
from tests.test_ranking import bdns, eu

TODAY = date(2026, 11, 12)


def res(budget=100_000, grants=(), lead=6):
    return fg.compute_gap(budget, list(grants), TODAY, lead)


def grant(amount, end, start=None):
    return {"name": "G", "amount": amount, "start": start, "end": end}


# one grant of 100,000 covering Nov 2026 - Mar 2027 start..end: runs out in about Sep 2027
R = res(100_000, [grant(60_000, "2027-03-31", "2026-11-12")], lead=3)


def test_runs_out_date_used_below_is_known():
    assert R.runs_out is not None and R.runs_out.year == 2027 and R.gap > 0


def test_call_in_time():
    c = bdns(1, end="2027-01-15")                 # arrival Apr 2027, before the money runs out
    f = gf.assess(c, R)
    assert f.timing_level == "ok" and f.uncovered_months == 0 and "in time" in f.timing and "Apr 2027" in f.timing


def test_call_late_counts_whole_months_rounded_up():
    runs_out = R.runs_out
    late = fg.add_months(runs_out, 5)             # arrival = runs_out + 5 months  -> deadline = that - lead
    deadline = fg.add_months(late, -R.lead_months)
    c = bdns(1, end=deadline.isoformat())
    f = gf.assess(c, R)
    assert f.timing_level == "late" and f.uncovered_months == 5 and "5 uncovered months" in f.timing
    c2 = bdns(1, end=(deadline + (date(2030, 1, 2) - date(2030, 1, 1))).isoformat())    # one day later: rounds up
    assert gf.assess(c2, R).uncovered_months == 6


def test_one_uncovered_month_is_singular():
    deadline = fg.add_months(fg.add_months(R.runs_out, 1), -R.lead_months)
    assert "1 uncovered month." in gf.assess(bdns(1, end=deadline.isoformat()), R).timing


def test_apply_by_already_passed_is_said_clearly():
    r = res(100_000, [], lead=6)                  # no grants: runs out today, apply-by passed
    assert r.apply_asap
    f = gf.assess(bdns(1, end="2027-01-15"), r)
    assert f.timing_level == "late" and "closer than the lead time" in f.timing


def test_no_gap_result_or_no_budget_asks_for_the_calculation():
    for r in (None, res(0)):
        f = gf.assess(bdns(1), r)
        assert f.timing_level == "unknown" and f.uncovered_months is None and "Fill in your funding needs" in f.timing


def test_call_without_a_valid_deadline_is_not_estimated():
    f = gf.assess(bdns(1, end=None), R)
    assert f.timing_level == "unknown" and "No valid deadline" in f.timing


def test_eu_with_deadline_timing_and_size_cases():
    gap = R.gap
    c = eu(1)
    c.update(min_grant=None, max_grant=gap / 4)
    f = gf.assess(c, R)
    assert "25%" in f.size and f.size_level == "warn"                       # a quarter of the need: never shown as good news
    c.update(min_grant=None, max_grant=gap * 0.75)
    assert "75%" in gf.assess(c, R).size and gf.assess(c, R).size_level == "info"
    c.update(min_grant=gap / 2, max_grant=gap * 2)
    assert "whole gap" in gf.assess(c, R).size and gf.assess(c, R).size_level == "ok"
    c.update(min_grant=gap * 2, max_grant=gap * 3)
    assert "above your gap" in gf.assess(c, R).size and gf.assess(c, R).size_level == "warn"
    c.update(min_grant=None, max_grant=None)
    assert gf.assess(c, R).size == "Grant size: not stated."


def test_bdns_size_is_check_the_rules_except_when_the_whole_budget_is_below_the_gap():
    assert "check the rules" in gf.assess(bdns(1, budget=10_000_000), R).size
    f = gf.assess(bdns(1, budget=1_000), R)
    assert f.size_level == "warn" and "smaller than your gap" in f.size
    assert "check the rules" in gf.assess(bdns(1, budget=None), R).size


def test_no_gap_means_no_size_claims_from_the_gap():
    covered = res(100_000, [grant(100_000, "2027-11-11", "2026-11-12")])
    c = eu(1)
    c.update(min_grant=1000, max_grant=5000)
    assert "Covers" not in gf.assess(c, covered).size


# ------------------------------------------------------------------ sorting


def test_sort_by_earliest_deadline():
    calls = [bdns(1, end="2027-03-01"), bdns(2, end="2027-01-10"), bdns(3, end=None)]
    out = gf.sort_calls(calls, gf.SORT_DEADLINE, R)
    assert [c["bdns_code"] for c in out] == ["1002", "1001", "1003"]


def test_sort_by_timing_puts_in_time_first_then_least_uncovered_then_unknown():
    late_n = lambda n: fg.add_months(fg.add_months(R.runs_out, n), -R.lead_months).isoformat()  # noqa: E731
    calls = [bdns(1, end=late_n(4)), bdns(2, end=late_n(1)), bdns(3, end="2027-01-15"), bdns(4, end=None)]
    out = gf.sort_calls(calls, gf.SORT_TIMING, R)
    assert [c["bdns_code"] for c in out] == ["1003", "1002", "1001", "1004"]


def test_sort_ranked_keeps_ai_order_for_best_fit_and_not_eligible_last():
    def row(n, end, elig="eligible", score=50):
        return {"item": {"call": bdns(n, end=end)}, "ai": {"eligibility": elig, "fit_score": score}}
    rows = [row(1, "2027-03-01", score=90), row(2, "2027-01-10", "not_eligible"), row(3, "2027-02-01", score=70)]
    assert gf.sort_ranked(rows, gf.SORT_FIT, R) == rows
    out = gf.sort_ranked(rows, gf.SORT_DEADLINE, R)
    assert [r["item"]["call"]["bdns_code"] for r in out] == ["1003", "1001", "1002"]


# ------------------------------------------------------------------ too soon (closing in under 10 days)


def test_a_call_closing_in_under_10_days_is_never_good_news():
    for end in ("2026-11-12", "2026-11-15", "2026-11-21"):         # today, +3, +9 days
        f = gf.assess(bdns(1, end=end), R, TODAY if end != "2026-11-15" else date(2026, 11, 12))
        assert f.too_soon and f.timing_level == "late" and "in time" not in f.timing and "too soon" in f.timing
    f = gf.assess(bdns(1, end="2026-11-22"), R, TODAY)              # exactly 10 days: fine
    assert not f.too_soon and f.timing_level == "ok" and "in time" in f.timing


def test_sort_by_timing_puts_calls_closing_soon_last():
    calls = [bdns(1, end="2026-11-12"), bdns(2, end="2027-01-15"), bdns(3, end="2026-11-18"),
             bdns(4, end=fg.add_months(fg.add_months(R.runs_out, 3), -R.lead_months).isoformat())]
    out = gf.sort_calls(calls, gf.SORT_TIMING, R, TODAY)
    assert [c["bdns_code"] for c in out] == ["1002", "1004", "1001", "1003"]   # in time, late, then the two too-soon ones


# ------------------------------------------------------------------ Step F5: amount sought and partners


def test_size_uses_the_amount_sought_instead_of_the_gap_when_it_is_set():
    c = eu(1)
    c.update(min_grant=None, max_grant=20_000)
    sought = {"amount": 80_000}
    f = gf.assess(c, R, needs=sought)
    assert "25%" in f.size and "the amount you are seeking" in f.size and "your gap" not in f.size
    assert "your gap" in gf.assess(c, R).size                                  # no amount: the gap, as before
    c.update(min_grant=90_000, max_grant=120_000)
    f = gf.assess(c, R, needs=sought)
    assert f.size_level == "warn" and "above the amount you are seeking" in f.size
    c.update(min_grant=10_000, max_grant=200_000)
    assert "the whole amount you are seeking" in gf.assess(c, R, needs=sought).size


def test_bdns_budget_below_the_amount_sought_is_a_warning():
    f = gf.assess(bdns(1, budget=50_000), R, needs={"amount": 400_000})
    assert f.size_level == "warn" and "smaller than the amount you are seeking" in f.size
    assert gf.assess(bdns(1, budget=50_000), R, needs={"amount": 0}).size_level == "info"


def test_amount_sought_works_without_a_calculated_gap():
    c = eu(1)
    c.update(min_grant=None, max_grant=20_000)
    assert "25%" in gf.assess(c, None, needs={"amount": 80_000}).size


def test_eu_call_with_partners_no_gets_a_note_but_not_bdns_and_not_maybe():
    assert gf.assess(eu(1), R, needs={"partners": "no"}).partners_note.startswith("EU calls usually need partners")
    assert gf.assess(bdns(1), R, needs={"partners": "no"}).partners_note == ""
    assert gf.assess(eu(1), R, needs={"partners": "maybe"}).partners_note == ""
    assert gf.assess(eu(1), R).partners_note == ""
