"""Funding gap, money-runs-out date and must-apply-by date. Pure functions: no Streamlit, no API calls.

Model (shown to the user in the app, so keep it simple and keep the two in sync):
  * Window: the next 12 months, from `today` (included) to the same day next year (excluded).
  * Spending: the annual budget is spent evenly over the window.
  * Each grant is spread evenly between its start and end date (both included). With no start date it
    is assumed to be a 12-month grant that ends on the end date.
  * Confirmed funding = for each grant, the part of its amount that falls inside the window.
  * Gap = budget - confirmed funding (never below 0).
  * Money runs out on the first day when the funding received since today (grants pay out evenly,
    unspent money carries forward) is lower than the spending since today. Surplus early in the
    year therefore delays the date, which keeps it consistent with the gap. If funding is already
    below spending today, the date is today. Shortfalls below 0.5 % of spending are ignored.
  * Iteration 2: the need is the AMOUNT REQUESTED when one is given (confirmed funding is then not subtracted: the
    request is explicit); the annual budget model above is used only when no amount is given.
  * Must apply by = the date the money is needed (the user's "need by" date; without one, the money-runs-out date
    of the budget model) - lead time (default 6 months: grant money arrives months after the deadline). If that
    date is in the past the need is "too close": no past date is ever shown as the main message, the app says so
    and points to faster routes (donations, emergency philanthropy, bridge financing).
  * The 0.5 % tolerance avoids false gaps from rounding and leap years.
Not modelled: cash reserves, multi-year budgets, uneven spending, grants not yet confirmed.
"""
from __future__ import annotations

import calendar
import math
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

import i18n
from i18n import mark, t

WINDOW_MONTHS = 12
DEFAULT_LEAD_MONTHS = 6
MAX_LEAD_MONTHS = 60
COVERAGE_TOLERANCE = 0.005


class FundingGapError(ValueError):
    """Wrong input for the funding-gap calculation; the message is meant for the user."""


# ------------------------------------------------------------------------ dates


def add_months(d: date, months: int) -> date:
    """Calendar-safe month arithmetic: 31 Jan + 1 month = 28/29 Feb."""
    index = d.year * 12 + (d.month - 1) + months
    year, month = divmod(index, 12)
    return date(year, month + 1, min(d.day, calendar.monthrange(year, month + 1)[1]))


def _blank(v) -> bool:
    """None, '', whitespace, NaN and pandas NaT/NA all count as 'empty'."""
    if v is None:
        return True
    if isinstance(v, str):
        return not v.strip()
    try:
        return bool(v != v)  # NaN and NaT are not equal to themselves
    except (TypeError, ValueError):
        return False


is_blank = _blank  # public name for other modules


def parse_date(v) -> date | None:
    """date / datetime / 'YYYY-MM-DD' / 'DD/MM/YYYY' -> date; empty -> None; anything else -> FundingGapError."""
    if _blank(v):
        return None
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    if isinstance(v, str):
        s = v.strip()
        for fmt in ("%Y-%m-%d", "%d/%m/%Y"):
            try:
                return datetime.strptime(s, fmt).date()
            except ValueError:
                pass
    raise FundingGapError(t("'{value}' is not a valid date (use YYYY-MM-DD or DD/MM/YYYY).", value=v))


def parse_money(v, what: str = mark("amount")) -> float:
    """A finite number >= 0 (numbers or plain numeric text) -> float; anything else -> FundingGapError."""
    if _blank(v) or isinstance(v, bool):
        raise FundingGapError(t("The {what} is missing.", what=t(what)))
    try:
        x = float(v.replace(" ", "") if isinstance(v, str) else v)
    except (TypeError, ValueError):
        raise FundingGapError(t("The {what} '{value}' is not a number.", what=t(what), value=v)) from None
    if not math.isfinite(x):
        raise FundingGapError(t("The {what} '{value}' is not a valid number.", what=t(what), value=v))
    if x < 0:
        raise FundingGapError(t("The {what} cannot be negative.", what=t(what)))
    return x


# ----------------------------------------------------------------------- grants


@dataclass(frozen=True)
class Grant:
    name: str
    amount: float
    end: date
    start: date | None = None  # None: assumed 12-month grant ending on `end`

    @property
    def start_assumed(self) -> bool:
        return self.start is None

    @property
    def effective_start(self) -> date:
        return self.start or add_months(self.end, -12) + timedelta(days=1)

    @property
    def period_days(self) -> int:
        return (self.end - self.effective_start).days + 1


def clean_grants(rows) -> tuple[list[Grant], list[str]]:
    """Turn table rows ({name, amount, start, end}) into Grants. Fully empty rows are skipped.
    Returns (valid grants, one message per bad row): a bad row never stops the others."""
    grants: list[Grant] = []
    errors: list[str] = []
    for i, row in enumerate(rows or [], 1):
        if not isinstance(row, dict):
            errors.append(t("Row {i}: not a valid row.", i=i))
            continue
        if all(_blank(row.get(k)) for k in ("name", "amount", "start", "end")):
            continue
        name = "" if _blank(row.get("name")) else str(row["name"]).strip()
        label = t("Row {i}", i=i) + (f" ({name})" if name else "")
        try:
            amount = parse_money(row.get("amount"), mark("amount"))
            end = parse_date(row.get("end"))
            if end is None:
                raise FundingGapError(t("The end date is missing."))
            start = parse_date(row.get("start"))
            if start is not None and start > end:
                raise FundingGapError(t("The start date is after the end date."))
        except FundingGapError as e:
            errors.append(f"{label}: {e}")
            continue
        grants.append(Grant(name or t("Grant {i}", i=i), amount, end, start))
    return grants, errors


# ------------------------------------------------------------------ calculation


@dataclass
class GrantLine:
    name: str
    amount: float
    start: date
    end: date
    start_assumed: bool
    counted: float  # part of the amount that falls inside the 12-month window
    note: str = ""


@dataclass
class GapResult:
    today: date
    window_end: date           # last day of the window
    budget: float
    confirmed: float           # confirmed funding inside the window
    gap: float
    runs_out: date | None      # None only when there is nothing to fund (budget 0)
    lead_months: int
    apply_by: date | None      # None if it is already past (see apply_asap) or there is nothing to fund
    apply_by_computed: date | None  # runs_out - lead time, even when it is in the past
    apply_asap: bool           # True = "too close": the apply-by date would be in the past
    lines: list[GrantLine] = field(default_factory=list)
    source: str = "budget"     # "requested" (the amount the NGO asks for) | "budget" (annual budget minus confirmed funding)
    need_by: date | None = None   # the date typed by the user (None: not given)

    @property
    def too_close(self) -> bool:
        return self.apply_asap

    @property
    def covered(self) -> bool:
        return self.gap == 0


def compute_gap(budget, grants, today: date | None = None,
                lead_months: int = DEFAULT_LEAD_MONTHS, amount_requested=None, need_by=None) -> GapResult:
    """See the module docstring for the model. `grants`: Grant objects or table rows (dicts).
    `amount_requested`: the need, when the NGO gave one (else the budget model). `need_by`: the date the money is needed."""
    today = today or date.today()
    budget = parse_money(budget, mark("annual budget"))
    requested = None if _blank(amount_requested) else (parse_money(amount_requested, mark("amount you are looking for")) or None)
    need_by = parse_date(need_by)
    if isinstance(lead_months, bool) or not isinstance(lead_months, int) or not 0 <= lead_months <= MAX_LEAD_MONTHS:
        raise FundingGapError(t("The lead time must be a whole number of months between 0 and {max}.", max=MAX_LEAD_MONTHS))
    if any(not isinstance(g, Grant) for g in grants or []):
        grants, errors = clean_grants(grants)
        if errors:
            raise FundingGapError(" ".join(errors))
    grants = list(grants or [])

    window_end_excl = add_months(today, WINDOW_MONTHS)
    window_last = window_end_excl - timedelta(days=1)
    window_days = (window_end_excl - today).days

    lines: list[GrantLine] = []
    active: list[Grant] = []
    confirmed = 0.0
    for g in grants:
        start, end = g.effective_start, g.end
        if end < today:
            note = t("ended on {date}: not counted", date=end.isoformat())
            counted = 0.0
        else:
            overlap = (min(end, window_last) - max(start, today)).days + 1
            counted = g.amount * max(0, overlap) / g.period_days
            note = t("starts later: counted from its start date") if start > today else ""
            active.append(g)
        confirmed += counted
        lines.append(GrantLine(g.name, g.amount, start, end, g.start_assumed, round(counted, 2), note))

    gap = max(0.0, budget - confirmed)
    if gap < COVERAGE_TOLERANCE * budget:
        gap = 0.0
    source = "budget"
    if requested:
        source, gap = "requested", requested

    runs_out = apply_by_computed = apply_by = None
    apply_asap = False
    if source == "budget" and budget > 0:
        need = budget / window_days                      # spending per day
        events = sorted({today} | {d for g in active for d in (g.effective_start, g.end + timedelta(days=1))
                                   if d > today})
        balance = 0.0                                    # funding received minus spending, since today
        for k, day in enumerate(events):
            funding = sum(g.amount / g.period_days for g in active if g.effective_start <= day <= g.end)
            slope = funding - need
            if abs(slope) < COVERAGE_TOLERANCE * need:
                slope = 0.0                              # rounding noise (leap years, rounded amounts)
            length = (events[k + 1] - day).days if k + 1 < len(events) else None   # None: no more events
            if slope < 0 and (length is None or balance + slope * length < 0):
                runs_out = day + timedelta(days=int(balance / -slope + 1e-9))
                break
            balance += slope * (length or 0)
    if gap > 0 and need_by is not None:
        runs_out = need_by                               # the user's own date beats the model
    if runs_out is not None:
        apply_by_computed = add_months(runs_out, -lead_months)
        if apply_by_computed < today:
            apply_asap = True
        else:
            apply_by = apply_by_computed

    return GapResult(today=today, window_end=window_last, budget=budget, confirmed=round(confirmed, 2),
                     gap=round(gap, 2), runs_out=runs_out, lead_months=lead_months, apply_by=apply_by,
                     apply_by_computed=apply_by_computed, apply_asap=apply_asap, lines=lines,
                     source=source, need_by=need_by)


# ------------------------------------------------------------------- user text


def fmt_date(d: date, lang: str | None = None) -> str:
    return i18n.short_date(d, lang)


def assumptions_line(lead_months: int, lang: str | None = None) -> str:
    return t("Assumptions: 12-month window from today; the budget is spent evenly; each grant is spread evenly "
             "over its dates (12 months ending on the end date if no start date is given); "
             "lead time {months} months.", lang, months=lead_months)


def headline(r: GapResult, lang: str | None = None) -> str:
    """The sentence shown to the user (lang='en' fixes English, e.g. for the text sent to the AI).
    A past apply-by date is never the main message: a need that is too close says so instead."""
    if r.source == "budget" and r.budget == 0:
        return t("Enter the amount you are looking for (or your annual budget) to calculate the funding gap.", lang)
    need = i18n.money(r.gap, lang)
    if r.gap == 0:
        if r.apply_asap:
            return t("No funding gap in the next 12 months, but funding falls short from {date}, sooner than a grant "
                     "pays out ({months} months after the deadline). See the faster routes below.", lang,
                     date=fmt_date(r.runs_out, lang), months=r.lead_months)
        return t("No funding gap in the next 12 months. Funding falls short from {date}: apply by {apply_by}.", lang,
                 date=fmt_date(r.runs_out, lang), apply_by=fmt_date(r.apply_by, lang))
    if r.runs_out is None:
        return t("You need about {need}. Add the date you need the money by to see when to apply.", lang, need=need)
    if r.apply_asap:
        if r.need_by is None and r.runs_out <= r.today:
            return t("You need about {need}, and your current funding is already short. A public grant pays out about "
                     "{months} months after the deadline, so look at the faster routes below.", lang, need=need,
                     months=r.lead_months)
        return t("You need about {need} by {date}. That is too soon for a public grant: the money usually arrives about "
                 "{months} months after the deadline. Look at the faster routes below.", lang, need=need,
                 date=fmt_date(r.runs_out, lang), months=r.lead_months)
    if r.need_by is not None:
        return t("You need about {need} by {date}: apply by {apply_by}.", lang, need=need,
                 date=fmt_date(r.runs_out, lang), apply_by=fmt_date(r.apply_by, lang))
    return t("You need about {need}, apply by {apply_by}.", lang, need=need, apply_by=fmt_date(r.apply_by, lang))


def faster_routes(lang: str | None = None) -> list[str]:
    """Where to look when a public grant cannot arrive in time (shown when the need date is too close)."""
    return [t("Donations: a campaign to individuals, companies or your own members and volunteers.", lang),
            t("Emergency philanthropy: emergency or rapid-response funds of foundations (they decide faster than public calls).", lang),
            t("Bridge financing: a short-term loan or credit line that you repay when a confirmed grant is paid.", lang)]


def other_routes(lang: str | None = None) -> list[str]:
    """Funding that is not a public grant: this app does not search it, so the user is only pointed to it."""
    return [t("Loans and credit lines from ethical banks or public lending bodies.", lang),
            t("Corporate sponsorship and company partnerships.", lang),
            t("Impact investment (for projects that earn some income).", lang),
            t("Crowdfunding and regular individual donations.", lang),
            t("Private foundations and their own calls.", lang)]
