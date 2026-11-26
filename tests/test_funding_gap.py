"""Tests for funding_gap.py: pure functions, fixed 'today' so results are stable."""
from datetime import date

import pytest

import funding_gap as fg
from funding_gap import FundingGapError, Grant

TODAY = date(2026, 11, 12)


def g(amount, end, start=None, name="G"):
    return Grant(name, amount, date.fromisoformat(end), date.fromisoformat(start) if start else None)


# ---- dates -------------------------------------------------------------------------

def test_add_months_is_calendar_safe():
    assert fg.add_months(date(2026, 1, 31), 1) == date(2026, 2, 28)
    assert fg.add_months(date(2027, 1, 31), 1) == date(2027, 2, 28)
    assert fg.add_months(date(2028, 1, 31), 1) == date(2028, 2, 29)
    assert fg.add_months(date(2026, 11, 12), 12) == date(2027, 11, 12)
    assert fg.add_months(date(2026, 3, 15), -6) == date(2025, 9, 15)


# ---- the main scenarios --------------------------------------------------------------

def test_no_grants_whole_budget_is_the_gap_and_apply_asap():
    r = fg.compute_gap(100_000, [], TODAY)
    assert r.gap == 100_000 and r.confirmed == 0
    assert r.runs_out == TODAY            # nothing covers the budget, so it "runs out" today
    assert r.apply_asap and r.apply_by is None
    assert "faster routes" in fg.headline(r) and r.too_close


def test_fully_funded_for_the_year_has_no_gap():
    r = fg.compute_gap(100_000, [g(100_000, "2027-11-11", "2026-11-12")], TODAY)  # exactly the window
    assert r.gap == 0 and r.covered
    assert r.runs_out == date(2027, 11, 12)   # the day after the grant ends
    assert r.apply_by == date(2027, 5, 12)    # minus 6 months
    assert "No funding gap" in fg.headline(r)


def test_grant_ending_mid_year_sets_runs_out_after_the_surplus_is_used():
    # A: 70,000 (12 months, ends in 9 months) + B: 50,000 (12 months from today); budget 100,000.
    # Together 120k/year until A ends (surplus builds up), then only 50k/year: the surplus (about
    # 15,000) lasts ~3.6 more months, so money runs out just after the 12-month window.
    grants = [g(70_000, "2027-08-12", name="A"), g(50_000, "2027-11-11", name="B")]
    r = fg.compute_gap(100_000, grants, TODAY)
    assert r.gap == 0                                    # 102,548 confirmed inside the window
    assert r.confirmed == pytest.approx(70_000 * 274 / 365 + 50_000, abs=1)
    assert date(2027, 11, 12) < r.runs_out < date(2027, 12, 15)
    assert r.apply_by == fg.add_months(r.runs_out, -6) and not r.apply_asap
    assert f"apply by {fg.fmt_date(r.apply_by)}" in fg.headline(r)


def test_grant_that_stops_mid_window_runs_out_the_day_after_it_ends():
    # a single 12-month grant exactly matching the budget, ending in 6 months: no surplus to carry
    r = fg.compute_gap(100_000, [g(100_000, "2027-05-12")], TODAY)
    assert r.runs_out == date(2027, 5, 13)
    assert r.gap == pytest.approx(100_000 - 100_000 * 182 / 365, abs=1)
    assert r.apply_by == date(2026, 11, 13) and not r.apply_asap   # tomorrow: not past yet


def test_underfunded_from_day_one_runs_out_today():
    r = fg.compute_gap(150_000, [g(70_000, "2027-08-12"), g(50_000, "2027-11-11")], TODAY)  # 120k/yr < 150k
    assert r.runs_out == TODAY and r.apply_asap
    assert r.gap == pytest.approx(150_000 - r.confirmed)


def test_only_the_part_inside_the_window_is_counted():
    # 12-month grant of 120,000 that ends in exactly 6 months: about half of it is still in the window
    r = fg.compute_gap(200_000, [g(120_000, "2027-05-12")], TODAY)
    line = r.lines[0]
    assert line.counted == pytest.approx(120_000 * 182 / 365, abs=1)  # 12 Nov 2026 .. 12 May 2027 = 182 days
    assert r.confirmed == pytest.approx(line.counted)


def test_grant_longer_than_window_is_counted_partially():
    # 3-year grant, 3,650 days: 365 of them fall in the window
    r = fg.compute_gap(10_000, [g(36_500, "2029-11-11", "2026-11-12")], TODAY)
    assert r.confirmed == pytest.approx(36_500 * 365 / 1096, abs=1)


def test_grant_that_starts_later_is_counted_from_its_start():
    r = fg.compute_gap(100_000, [g(100_000, "2028-02-11", "2027-02-12")], TODAY)
    assert r.confirmed == pytest.approx(100_000 * 273 / 365, abs=1)   # 12 Feb..11 Nov 2027
    assert r.runs_out == TODAY and r.apply_asap  # nothing covers the period before it starts


def test_ended_grant_is_ignored_and_explained():
    r = fg.compute_gap(50_000, [g(40_000, "2026-06-30")], TODAY)
    assert r.confirmed == 0 and "ended" in r.lines[0].note


def test_surplus_funding_gives_zero_gap_not_negative():
    r = fg.compute_gap(50_000, [g(200_000, "2027-11-11", "2026-11-12")], TODAY)
    assert r.gap == 0


def test_tolerance_ignores_leap_year_rounding():
    # 100k annual grant in a leap-year period must not create a false gap against a 100k budget
    # no start date: 366-day period (1 Mar 2027 .. 29 Feb 2028) against a 365-day window
    r = fg.compute_gap(100_000, [g(100_000, "2028-02-29")], date(2027, 3, 1))
    assert r.gap == 0
    assert r.runs_out == date(2028, 3, 1)


# ---- apply-by and lead time ----------------------------------------------------------------

def test_apply_by_date_in_the_past_shows_warning_not_a_date():
    r = fg.compute_gap(100_000, [g(100_000, "2027-02-11")], TODAY)   # runs out Feb 2027, lead 6m -> Aug 2026
    assert r.apply_asap and r.apply_by is None
    assert r.apply_by_computed < TODAY
    assert "faster routes" in fg.headline(r) and "2026" not in fg.headline(r)


def test_lead_time_is_adjustable():
    grants = [g(100_000, "2028-11-11", "2027-11-12")]
    r6 = fg.compute_gap(100_000, [g(100_000, "2027-11-11", "2026-11-12")], TODAY, lead_months=6)
    r0 = fg.compute_gap(100_000, [g(100_000, "2027-11-11", "2026-11-12")], TODAY, lead_months=0)
    r12 = fg.compute_gap(100_000, [g(100_000, "2027-11-11", "2026-11-12")], TODAY, lead_months=12)
    assert r0.apply_by == r0.runs_out == date(2027, 11, 12)
    assert r6.apply_by == date(2027, 5, 12)
    assert r12.apply_by == date(2026, 11, 12)   # exactly today is not "past"
    assert not r12.apply_asap
    assert grants  # unused helper data keeps the intent readable


def test_zero_budget_has_nothing_to_fund():
    r = fg.compute_gap(0, [], TODAY)
    assert r.gap == 0 and r.runs_out is None and r.apply_by is None and not r.apply_asap
    assert "Enter the amount you are looking for" in fg.headline(r)


# ---- wrong inputs ---------------------------------------------------------------------------

@pytest.mark.parametrize("bad", [-1, "abc", None, "", float("nan"), float("inf"), True])
def test_bad_budget_is_a_clear_error(bad):
    with pytest.raises(FundingGapError):
        fg.compute_gap(bad, [], TODAY)


@pytest.mark.parametrize("bad", [-1, 61, 1.5, "6", None, True])
def test_bad_lead_time_is_a_clear_error(bad):
    with pytest.raises(FundingGapError):
        fg.compute_gap(1000, [], TODAY, lead_months=bad)


def test_clean_grants_reports_each_bad_row_and_keeps_the_good_ones():
    rows = [
        {"name": "Good", "amount": 1000, "start": None, "end": "2027-06-30"},
        {"name": "Negative", "amount": -5, "end": "2027-06-30"},
        {"name": "No end", "amount": 10, "end": ""},
        {"name": "Bad date", "amount": 10, "end": "31-31-2027"},
        {"name": "Backwards", "amount": 10, "start": "2027-06-30", "end": "2027-01-01"},
        {"name": "Text amount", "amount": "lots", "end": "2027-06-30"},
        {"name": "", "amount": None, "start": None, "end": None},       # empty row: skipped silently
        "not a row",
        {"name": "Spanish date", "amount": "2 500", "end": "30/06/2027"},
    ]
    grants, errors = fg.clean_grants(rows)
    assert [x.name for x in grants] == ["Good", "Spanish date"]
    assert grants[1].amount == 2500 and grants[1].end == date(2027, 6, 30)
    assert len(errors) == 6
    assert any("Row 2 (Negative)" in e and "negative" in e for e in errors)
    assert any("end date is missing" in e for e in errors)
    assert any("after the end date" in e for e in errors)


def test_clean_grants_handles_pandas_nan_and_nat():
    nan = float("nan")
    grants, errors = fg.clean_grants([{"name": nan, "amount": 100, "start": nan, "end": date(2027, 1, 1)}])
    assert not errors and grants[0].start is None and grants[0].name == "Grant 1"


def test_compute_gap_accepts_raw_rows_and_rejects_bad_ones():
    r = fg.compute_gap(1000, [{"name": "x", "amount": 500, "end": "2027-11-11", "start": "2026-11-12"}], TODAY)
    assert r.confirmed == 500
    with pytest.raises(FundingGapError, match="Row 1"):
        fg.compute_gap(1000, [{"name": "x", "amount": -1, "end": "2027-11-11"}], TODAY)


def test_none_grants_means_no_grants():
    assert fg.compute_gap(1000, None, TODAY).gap == 1000


def test_assumptions_line_names_window_spending_and_lead_time():
    line = fg.assumptions_line(4)
    assert "12-month" in line and "evenly" in line and "4 months" in line
