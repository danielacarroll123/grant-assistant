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
import i18n
from i18n import mark, t

ESTIMATE_LINE = mark("Estimate: deadline + your lead time, not a promise.")
SORT_FIT, SORT_DEADLINE, SORT_TIMING = (mark("Best fit (AI)"), mark("Earliest deadline"),
                                        mark("Best timing for the gap"))


@dataclass
class GapFit:
    timing: str                    # one sentence ("" when there is nothing to say)
    timing_level: str              # "ok" | "late" | "unknown" ("ok" only when there is also time to prepare)
    uncovered_months: int | None   # 0 = in time; None = cannot tell
    size: str
    size_level: str                # "ok" | "info" | "warn"
    partners_note: str = ""        # an EU call although the NGO does not want partners (Step F5)
    too_soon: bool = False         # closes in fewer than guardrails.SOON_DAYS days: never shown as good news


def _money(v) -> str:
    return i18n.money(float(v))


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
    return (result is not None and result.runs_out is not None
            and (result.budget > 0 or getattr(result, "source", "budget") == "requested"))


def showable(result) -> bool:
    """Show the gap-fit block when there is something to say: a need amount (size) or dates (timing)."""
    return result is not None and (usable(result) or result.gap > 0)


def too_soon(call: dict, today: date) -> bool:
    n = gr.days_left(call, today)
    return n is not None and 0 <= n < gr.SOON_DAYS


def timing(call: dict, result, today: date | None = None) -> tuple[str, str, int | None]:
    if not usable(result):
        if result is not None and result.gap > 0 and result.runs_out is None:
            return t("Add the date you need the money by (step 2) to see how this call fits in time."), "unknown", None
        return t("Fill in your funding needs (step 2) to see how this call fits in time."), "unknown", None
    deadline = gr.call_deadline(call)
    if deadline is None:
        return t("No valid deadline: the timing cannot be estimated."), "unknown", None
    arrival = fg.add_months(deadline, result.lead_months)
    runs_out = result.runs_out
    arr, out = i18n.month_year(arrival), i18n.month_year(runs_out)
    if arrival <= runs_out:
        if too_soon(call, today or date.today()):
            return (t("Money would arrive about {arrival}; yours runs out {out}. But this call closes too soon "
                      "to prepare a good application.", arrival=arr, out=out), "late", 0)
        return t("Money would arrive about {arrival}; yours runs out {out}: in time.", arrival=arr, out=out), "ok", 0
    n = months_between(runs_out, arrival)
    text = (t("Money would arrive about {arrival}; yours runs out {out}: about {n} uncovered months.", arrival=arr, out=out, n=n)
            if n != 1 else
            t("Money would arrive about {arrival}; yours runs out {out}: about {n} uncovered month.", arrival=arr, out=out, n=n))
    if result.apply_asap:
        text += t(" Your need date is closer than the lead time, so a public grant alone will probably not arrive in time.")
    return text, "late", n


def amount_sought(needs: dict | None) -> float | None:
    """The amount the NGO says it is looking for (euros), or None: then the funding gap is the target."""
    try:
        return float((needs or {}).get("amount") or 0) or None
    except (TypeError, ValueError):
        return None


def size(call: dict, result, needs: dict | None = None) -> tuple[str, str]:
    """Grant size against the amount the NGO is looking for (Step F5), or against the funding gap when none is given."""
    sought = amount_sought(needs)
    gap = sought or (result.gap if result is not None and result.gap > 0 else None)
    what = t("the amount you are seeking") if sought else t("your gap")
    whole = t("the whole amount you are seeking") if sought else t("your whole gap")
    if "bdns_code" in call:
        total = _num(call.get("budget"))
        if gap and total is not None and total < gap:
            return (t("Smaller than what you need: could cover part of it. The whole budget of this call ({total}, shared by all applicants) is smaller than {what} ({gap}).",
                      total=_money(total), what=what, gap=_money(gap)), "warn")
        return t("Amount per grant: not in the data, check the rules."), "info"
    lo, hi = _num(call.get("min_grant")), _num(call.get("max_grant"))
    if lo is None and hi is None:
        return t("Grant size: not stated."), "info"
    rng = (t("{low} to {high}", low=_money(lo), high=_money(hi)) if lo and hi
           else t("up to {high}", high=_money(hi)) if hi else t("from {low}", low=_money(lo)))
    if not gap:
        return t("Grant size per project: {range}.", range=rng), "info"
    if hi is not None and hi < gap:
        return t("Grant size per project: {range}. Smaller than what you need: could cover part of it (at most about {share} of {what}, {gap}).", range=rng,
                 share=f"{hi / gap:.0%}", what=what, gap=_money(gap)), "info"
    if lo is not None and lo > gap:
        return t("Grant size per project: {range}. The minimum is above {what} ({gap}): more than you need.",
                 range=rng, what=what, gap=_money(gap)), "warn"
    return t("Grant size per project: {range}. Could cover {whole} ({gap}).", range=rng, whole=whole, gap=_money(gap)), "ok"


def assess(call: dict, result, today: date | None = None, needs: dict | None = None) -> GapFit:
    today = today or date.today()
    timing_text, level, months = timing(call, result, today)
    s, slevel = size(call, result, needs)
    partners = ""
    if (needs or {}).get("partners") == "no" and "bdns_code" not in call:
        partners = t("EU calls usually need partners from several countries, and you said you do not want partners.")
    return GapFit(timing_text, level, months, s, slevel, too_soon=too_soon(call, today), partners_note=partners)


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
    return sorted(rows, key=lambda r: (r["ai"]["eligibility"] == "not_eligible" or bool(r["ai"].get("blocking_requirement")),)
                  + sort_key(r["item"]["call"], mode, result, today))
