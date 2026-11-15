"""Step F2: how a call fits the funding gap, in time and in size. Pure code, no AI, no network.

Timing: estimated money arrival = call deadline + the lead time from the Funding gap tab, compared with the date the
money runs out (funding_gap.GapResult.runs_out). Uncovered months = whole months (rounded up) from runs-out to arrival.
Size: EU calls give a minimum / maximum grant; BDNS gives only the budget of the whole call (all applicants), so the
only certain size statement is that this whole budget is smaller than the gap.
The AI never sees or decides any of this: the fit score stays about the profile only.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date

import funding_gap as fg
import guardrails as gr

ESTIMATE_LINE = "Estimate: deadline + your lead time, not a promise."
SORT_FIT, SORT_DEADLINE, SORT_TIMING = "Best fit (AI)", "Earliest deadline", "Best timing for the gap"


@dataclass
class GapFit:
    timing: str                    # one sentence ("" when there is nothing to say)
    timing_level: str              # "ok" | "late" | "unknown" ("ok" only when there is also time to prepare)
    uncovered_months: int | None   # 0 = in time; None = cannot tell
    size: str
    size_level: str                # "ok" | "info" | "warn"
    too_soon: bool = False         # closes in fewer than guardrails.SOON_DAYS days: never shown as good news


def _money(v) -> str:
    return f"€{float(v):,.0f}"


def _num(v) -> float | None:
    if isinstance(v, bool):
        return None
    try:
        n = float(v)
    except (TypeError, ValueError):
        return None
    return n if n > 0 else None


def months_between(start: date, end: date) -> int:
    """Smallest whole number of months n >= 0 with start + n months >= end."""
    n = 0
    while fg.add_months(start, n) < end:
        n += 1
    return n


def usable(result) -> bool:
    return result is not None and result.budget > 0 and result.runs_out is not None


def too_soon(call: dict, today: date) -> bool:
    n = gr.days_left(call, today)
    return n is not None and 0 <= n < gr.SOON_DAYS


def timing(call: dict, result, today: date | None = None) -> tuple[str, str, int | None]:
    if not usable(result):
        return "Calculate your funding gap (tab 2) to see how this call fits in time.", "unknown", None
    deadline = gr.call_deadline(call)
    if deadline is None:
        return "No valid deadline: the timing cannot be estimated.", "unknown", None
    arrival = fg.add_months(deadline, result.lead_months)
    runs_out = result.runs_out
    arr, out = arrival.strftime("%b %Y"), runs_out.strftime("%b %Y")
    if arrival <= runs_out:
        if too_soon(call, today or date.today()):
            return (f"Money would arrive about {arr}; yours runs out {out}. But this call closes too soon "
                    "to prepare a good application.", "late", 0)
        return f"Money would arrive about {arr}; yours runs out {out}: in time.", "ok", 0
    n = months_between(runs_out, arrival)
    text = (f"Money would arrive about {arr}; yours runs out {out}: about {n} uncovered month{'s' if n != 1 else ''}.")
    if result.apply_asap:
        text += (f" The date to apply by ({fg.fmt_date(result.apply_by_computed)}) has already passed, "
                 "so no call can close in time for the current gap.")
    return text, "late", n


def size(call: dict, result) -> tuple[str, str]:
    gap = result.gap if usable(result) else None
    if "bdns_code" in call:
        total = _num(call.get("budget"))
        if gap and total is not None and total < gap:
            return (f"The whole budget of this call ({_money(total)}, shared by all applicants) is smaller than your gap "
                    f"({_money(gap)}).", "warn")
        return "Amount per grant: not in the data, check the rules.", "info"
    lo, hi = _num(call.get("min_grant")), _num(call.get("max_grant"))
    if lo is None and hi is None:
        return "Grant size: not stated.", "info"
    rng = f"{_money(lo)} to {_money(hi)}" if lo and hi else f"up to {_money(hi)}" if hi else f"from {_money(lo)}"
    if not gap:
        return f"Grant size per project: {rng}.", "info"
    if hi is not None and hi < gap:
        return f"Grant size per project: {rng}. Covers at most about {hi / gap:.0%} of your gap ({_money(gap)}).", "info"
    if lo is not None and lo > gap:
        return f"Grant size per project: {rng}. The minimum is above your gap ({_money(gap)}): more than you need.", "warn"
    return f"Grant size per project: {rng}. Could cover your whole gap ({_money(gap)}).", "ok"


def assess(call: dict, result, today: date | None = None) -> GapFit:
    today = today or date.today()
    t, level, months = timing(call, result, today)
    s, slevel = size(call, result)
    return GapFit(t, level, months, s, slevel, too_soon(call, today))


# ------------------------------------------------------------------ sorting (display order only, no API call)


def _deadline_key(call: dict):
    return gr.call_deadline(call) or date.max


def sort_key(call: dict, mode: str, result, today: date | None = None):
    if mode == SORT_TIMING:
        today = today or date.today()
        months = timing(call, result, today)[2]
        # calls closing in under SOON_DAYS days go last: too soon to prepare an application
        return (too_soon(call, today), months is None, months or 0, _deadline_key(call))
    return (_deadline_key(call),)


def sort_calls(calls: list[dict], mode: str, result, today: date | None = None) -> list[dict]:
    """Earliest deadline / best timing for plain call lists (stable)."""
    return sorted(calls, key=lambda c: sort_key(c, mode, result, today))


def sort_ranked(rows: list[dict], mode: str, result, today: date | None = None) -> list[dict]:
    """Ranked rows ({"item", "ai"}). 'Best fit' keeps the order given. Not-eligible calls stay last in every mode;
    ties keep the AI order (stable sort)."""
    if mode == SORT_FIT:
        return list(rows)
    return sorted(rows, key=lambda r: (r["ai"]["eligibility"] == "not_eligible",) + sort_key(r["item"]["call"], mode, result, today))
