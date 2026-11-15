"""Tokens and cost per AI run (cost per task is graded).

Prices are in USD per million tokens.
VERIFY: copied from https://platform.claude.com/docs/en/about-claude/pricing on 14 Nov 2026.
Check that page again before reporting final numbers; prices change.

Claude Haiku 5.5 is priced by prompt length: a request whose prompt is over 100,000 tokens
(all input tokens, including cache reads and writes) pays the higher rates for BOTH input and
output. Each request is priced on its own.

No profile or call text is ever written to the log: only counts, model name and timings.
"""
from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import i18n
from i18n import t

LOG_FILE = Path(__file__).resolve().parent / "data" / "cache" / "cost_log.jsonl"  # git-ignored

PRICES_VERIFIED_ON = "2026-11-14"

# model -> list of tiers (prompt_tokens_up_to, input $/MTok, output $/MTok); last tier has no limit
PRICES: dict[str, list[tuple[float, float, float]]] = {
    "claude-haiku-5-5": [(100_000, 0.10, 0.50), (float("inf"), 0.50, 2.50)],
    "claude-sonnet-5-5": [(float("inf"), 2.00, 10.00)],
}

# The one place that decides which model is used. Set the AI_MODEL environment variable / Streamlit secret to
# override it without a code change (it must be a model in PRICES, which also has its request settings).
DEFAULT_MODEL = "claude-haiku-5-5"      # for the demo: "claude-sonnet-5-5"


def current_model() -> str:
    name = (os.environ.get("AI_MODEL") or "").strip()
    if not name:
        return DEFAULT_MODEL
    if name not in PRICES or name not in MODEL_SETTINGS:
        raise CostLogError(t("AI_MODEL '{name}' is not supported. Use one of: {models}.", name=name,
                             models=", ".join(sorted(PRICES))))
    return name


# Request settings that differ per model. VERIFIED against the official docs on 14 Nov 2026
# (platform.claude.com/docs/en/models/haiku-5-5/migration-guide, .../sonnet-5-5/migration-guide,
#  .../build-with-claude/thinking):
#  - Haiku 5.5 accepts thinking {"type": "disabled"} (at effort high or below); "between_tools" is a 400.
#  - Sonnet 5.5 rejects thinking {"type": "disabled"} (400); {"type": "between_tools"} is the way to keep
#    thinking minimal (accepted at effort high or below, no other fields with it).
#  - Both reject temperature / top_p / top_k: never send them.
MODEL_SETTINGS: dict[str, dict] = {
    "claude-haiku-5-5": {"thinking": {"type": "disabled"}},
    "claude-sonnet-5-5": {"thinking": {"type": "between_tools"}},
}


def request_settings(model: str) -> dict:
    """Extra keyword arguments for messages.create for this model (a fresh copy)."""
    if model not in MODEL_SETTINGS:
        raise CostLogError(f"No request settings known for model '{model}'. Add it to MODEL_SETTINGS in cost_log.py.")
    return {k: dict(v) for k, v in MODEL_SETTINGS[model].items()}


# Safety guard: we refuse to send a prompt estimated above this (well under Haiku's 100K price step).
MAX_INPUT_TOKENS = 50_000
CHARS_PER_TOKEN = 3.0  # Spanish/Catalan text is about 3.5-4; 3 overestimates on purpose


class CostLogError(Exception):
    """Unknown model, or a prompt that is too large to send."""


class BudgetError(CostLogError):
    """A spending limit would be exceeded: nothing was sent."""


def estimate_tokens(text: str) -> int:
    """Cheap, deliberately pessimistic estimate (no API call)."""
    return int(len(text) / CHARS_PER_TOKEN) + 1


def check_input_size(estimated_tokens: int, limit: int = MAX_INPUT_TOKENS) -> None:
    if estimated_tokens > limit:
        raise CostLogError(t("The request is too large to send (about {tokens} tokens, limit {limit}). "
                             "Nothing was sent. Rank fewer calls or shorten the profile text.",
                             tokens=f"{estimated_tokens:,}", limit=f"{limit:,}"))


def _tier(model: str, prompt_tokens: int) -> tuple[float, float]:
    tiers = PRICES.get(model)
    if not tiers:
        raise CostLogError(f"No price known for model '{model}'. Add it to PRICES in cost_log.py.")
    for upto, price_in, price_out in tiers:
        if prompt_tokens <= upto:
            return price_in, price_out
    return tiers[-1][1], tiers[-1][2]


def cost_usd(model: str, input_tokens: int, output_tokens: int,
             cache_read_tokens: int = 0, cache_write_tokens: int = 0) -> float:
    """Cost of one request. Cache tokens are billed as normal input here (we do not use caching),
    but they count towards the prompt length that decides the price tier."""
    prompt_tokens = input_tokens + cache_read_tokens + cache_write_tokens
    price_in, price_out = _tier(model, prompt_tokens)
    return (prompt_tokens * price_in + output_tokens * price_out) / 1_000_000


@dataclass
class RunCost:
    model: str
    input_tokens: int
    output_tokens: int
    cost_usd: float
    cached: bool = False   # True: answer came from our own response cache, nothing was billed

    def line(self) -> str:
        if self.cached:
            return t("From cache: no new API call. Original run: {tin} in / {tout} out tokens, about ${usd}.",
                     tin=i18n.num(self.input_tokens), tout=i18n.num(self.output_tokens), usd=i18n.num(self.cost_usd, 4))
        return t("{tin} in / {tout} out tokens, about ${usd} ({model}).", tin=i18n.num(self.input_tokens),
                 tout=i18n.num(self.output_tokens), usd=i18n.num(self.cost_usd, 4), model=self.model)


def log_run(step: str, model: str, input_tokens: int, output_tokens: int, n_calls: int = 0,
            cached: bool = False, seconds: float | None = None, path: Path | None = None,
            **cache_tokens) -> RunCost:
    """Append one line to the log and return the cost. A cached run costs nothing new but is logged."""
    cost = cost_usd(model, input_tokens, output_tokens, **cache_tokens)
    entry = {
        "time": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "step": step, "model": model, "input_tokens": int(input_tokens),
        "output_tokens": int(output_tokens), "cost_usd": round(cost, 6),
        "billed_usd": 0.0 if cached else round(cost, 6),
        "n_calls": int(n_calls), "cached": bool(cached),
        "seconds": None if seconds is None else round(seconds, 2),
        "prices_verified_on": PRICES_VERIFIED_ON,
    }
    target = path or LOG_FILE
    base = None if cached else total_spent(target)   # read the file BEFORE appending, so nothing is counted twice
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")
    except OSError:
        pass  # logging must never break the app (the running total below still counts the spend)
    if base is not None:
        _TOTALS[target] = base + cost
    return RunCost(model, int(input_tokens), int(output_tokens), cost, cached)


# Total billed spend per log file, kept in the running process. Starts from the file (if it still exists), then
# grows with every billed run, so the total survives an unwritable log; it starts again if the server restarts
# and the file is gone.
_TOTALS: dict[Path, float] = {}


def total_spent(path: Path | None = None) -> float:
    target = path or LOG_FILE
    if target not in _TOTALS:
        _TOTALS[target] = summary(target)["billed_usd"]
    return _TOTALS[target]


@dataclass
class Budget:
    """Spending limits for the deployed app: total (all visitors, in this running process) and per session.
    check() runs before every paid call, with the worst case (full max_tokens of output); cache hits cost
    nothing and never reach it. No limits (None) = no check, as when running locally."""
    total_limit: float | None = None
    session_limit: float | None = None
    session_spent: float = 0.0
    log_path: Path | None = None

    def check(self, model: str, est_input_tokens: int, max_tokens: int) -> None:
        worst = cost_usd(model, est_input_tokens, max_tokens)
        total = total_spent(self.log_path)
        if self.total_limit is not None and total + worst > self.total_limit:
            raise BudgetError(t("The app's total AI spending limit has been reached (${used} used of "
                                "${limit}). Ranking and drafting are paused; searching and editing still "
                                "work. Please tell the app owner.", used=f"{total:.2f}", limit=f"{self.total_limit:.2f}"))
        if self.session_limit is not None and self.session_spent + worst > self.session_limit:
            raise BudgetError(t("Your session's AI spending limit has been reached (${used} used of "
                                "${limit}). Ranking and drafting are paused for this session. "
                                "Please tell the app owner if you need more.", used=f"{self.session_spent:.2f}",
                                limit=f"{self.session_limit:.2f}"))

    def record(self, run: "RunCost") -> None:
        if not run.cached:
            self.session_spent += run.cost_usd


def read_log(path: Path | None = None) -> list[dict]:
    """All valid log lines; damaged lines are skipped."""
    target = path or LOG_FILE
    try:
        text = target.read_text(encoding="utf-8")
    except OSError:
        return []
    rows = []
    for raw in text.splitlines():
        try:
            row = json.loads(raw)
        except ValueError:
            continue
        if isinstance(row, dict) and isinstance(row.get("billed_usd"), (int, float)):
            rows.append(row)
    return rows


def summary(path: Path | None = None) -> dict:
    rows = read_log(path)
    return {
        "runs": len(rows),
        "billed_runs": sum(1 for r in rows if not r.get("cached")),
        "input_tokens": sum(r.get("input_tokens", 0) for r in rows if not r.get("cached")),
        "output_tokens": sum(r.get("output_tokens", 0) for r in rows if not r.get("cached")),
        "billed_usd": round(sum(r["billed_usd"] for r in rows), 6),
    }


def by_step(path: Path | None = None) -> dict[str, dict]:
    """Per step (ranking, drafting, ...): runs, cached runs, tokens and billed USD, plus the average per billed run."""
    out: dict[str, dict] = {}
    for r in read_log(path):
        s = out.setdefault(str(r.get("step") or "?"), {"runs": 0, "billed_runs": 0, "cached_runs": 0, "input_tokens": 0,
                                                       "output_tokens": 0, "billed_usd": 0.0})
        s["runs"] += 1
        if r.get("cached"):
            s["cached_runs"] += 1
            continue
        s["billed_runs"] += 1
        s["input_tokens"] += int(r.get("input_tokens") or 0)
        s["output_tokens"] += int(r.get("output_tokens") or 0)
        s["billed_usd"] += float(r["billed_usd"])
    for s in out.values():
        n = s["billed_runs"]
        s["avg_usd"] = s["billed_usd"] / n if n else 0.0
        s["avg_input_tokens"] = s["input_tokens"] // n if n else 0
        s["avg_output_tokens"] = s["output_tokens"] // n if n else 0
    return out


CSV_COLUMNS = ("time", "step", "model", "input_tokens", "output_tokens", "billed_usd", "cached", "n_calls", "seconds")


def log_as_csv(path: Path | None = None) -> str:
    """The run log as CSV (counts, model and cost only: no profile or call text is ever logged)."""
    import csv
    import io
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(CSV_COLUMNS)
    for r in read_log(path):
        w.writerow([r.get(k, "") for k in CSV_COLUMNS])
    return buf.getvalue()


def price_table() -> list[dict]:
    """USD per million tokens for every model we know, with the prompt-size tiers spelled out."""
    rows = []
    for model, tiers in PRICES.items():
        for upto, p_in, p_out in tiers:
            rows.append({"Model": model, "Prompt size": "any" if upto == float("inf") and len(tiers) == 1 else
                         (f"up to {int(upto):,} tokens" if upto != float("inf") else "over 100,000 tokens"),
                         "Input $/M tokens": p_in, "Output $/M tokens": p_out})
    return rows


class Timer:
    def __enter__(self):
        self.t0 = time.monotonic()
        return self

    def __exit__(self, *exc):
        self.seconds = time.monotonic() - self.t0
        return False
