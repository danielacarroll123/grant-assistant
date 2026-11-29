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


def need_amount(result, needs: dict | None = None) -> float | None:
    """What the NGO needs, in euros: the amount it is seeking, else the funding gap, else None."""
    return amount_sought(needs) or (result.gap if result is not None and result.gap > 0 else None)


IMPOSSIBLE_BELOW = 0.10     # a call that can cover less than this share of the need is not a realistic route (batch 5)


def ceiling(call: dict, max_applicant: float | None = None) -> float | None:
    """The most ONE applicant could get from this call, as far as we know, in euros (None = unknown).
    Never confuses the two figures: the maximum per applicant (read from the rules, or the EU max grant per project) and
    the TOTAL budget of a BDNS call (shared by all applicants). The total is only an upper limit: one applicant cannot
    get more than the whole call, but the real maximum per applicant is usually far lower."""
    known = [v for v in (_num(max_applicant), _num(call.get("budget")) if "bdns_code" in call else _num(call.get("max_grant")))
             if v is not None]
    return min(known) if known else None


def coverage(call: dict, need: float | None, max_applicant: float | None = None) -> float | None:
    """ceiling / need (1.0 = the call alone could cover the whole need). None when either is unknown."""
    top = ceiling(call, max_applicant)
    return top / need if top is not None and need else None


def too_small(call: dict, need: float | None, max_applicant: float | None = None) -> bool:
    """Financially impossible as a single route: even the ceiling covers less than IMPOSSIBLE_BELOW of the need."""
    share = coverage(call, need, max_applicant)
    return share is not None and share < IMPOSSIBLE_BELOW


def size(call: dict, result, needs: dict | None = None, max_applicant: float | None = None) -> tuple[str, str]:
    """Grant size against the amount the NGO is looking for (Step F5), or against the funding gap when none is given.
    max_applicant: the maximum per applicant read from the call's rules (eligibility check), when known."""
    sought = amount_sought(needs)
    gap = sought or (result.gap if result is not None and result.gap > 0 else None)
    what = t("the amount you are seeking") if sought else t("your gap")
    whole = t("the whole amount you are seeking") if sought else t("your whole gap")
    mx = _num(max_applicant)
    if mx is not None:
        if not gap:
            return t("Max per applicant: {max} (read from the rules).", max=_money(mx)), "info"
        if mx < gap:
            share = (coverage(call, gap, mx) or mx / gap)
            return (t("Max per applicant: {max} (read from the rules). You need {need}: this call can cover at most {share}.",
                      max=_money(mx), need=_money(gap), share=f"{share:.0%}"), "warn" if share < 0.5 else "info")
        return t("Max per applicant: {max} (read from the rules). Enough for {what} ({gap}).", max=_money(mx), what=what, gap=_money(gap)), "ok"
    if "bdns_code" in call:
        total = _num(call.get("budget"))
        if gap and total is not None and total < gap:
            return (t("Smaller than what you need: could cover part of it. The whole budget of this call ({total}, shared by all applicants) is smaller than {what} ({gap}). "
                      "At most {share} of it could be covered, even if one applicant got the whole budget.",
                      total=_money(total), what=what, gap=_money(gap), share=f"{total / gap:.0%}"), "warn")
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
                 share=f"{hi / gap:.0%}", what=what, gap=_money(gap)), "warn" if hi / gap < 0.5 else "info"
    if lo is not None and lo > gap:
        return t("Grant size per project: {range}. The minimum is above {what} ({gap}): more than you need.",
                 range=rng, what=what, gap=_money(gap)), "warn"
    return t("Grant size per project: {range}. Could cover {whole} ({gap}).", range=rng, whole=whole, gap=_money(gap)), "ok"


def assess(call: dict, result, today: date | None = None, needs: dict | None = None,
           max_applicant: float | None = None) -> GapFit:
    today = today or date.today()
    timing_text, level, months = timing(call, result, today)
    s, slevel = size(call, result, needs, max_applicant)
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
