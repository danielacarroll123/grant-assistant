"""Code-side guardrails: what may be shown is decided here, never by the AI.

- A call is shown only with an official link and a deadline that is in the future (checked from the
  raw dates, not from any 'open' flag).
- AI text can never carry a link or a date into the interface: URLs are stripped from it.
- Call texts are untrusted: angle brackets are removed so they cannot close our <call> tags.
"""
from __future__ import annotations

import re
from datetime import date, datetime

_URL = re.compile(r"(https?://\S+|www\.\S+)", re.IGNORECASE)


def parse_iso(value) -> date | None:
    if not value or not isinstance(value, str):
        return None
    try:
        return datetime.strptime(value.strip()[:10], "%Y-%m-%d").date()
    except ValueError:
        return None


def call_deadline(call: dict) -> date | None:
    """Deadline of a normalised call: BDNS 'end_date', or the next future EU deadline."""
    if "next_deadline" in call or "deadlines" in call:  # EU call
        dls = [d for d in (parse_iso(x) for x in call.get("deadlines") or []) if d]
        return parse_iso(call.get("next_deadline")) or (max(dls) if dls else None)
    return parse_iso(call.get("end_date"))


def has_official_link(call: dict) -> bool:
    link = call.get("link")
    return isinstance(link, str) and link.lower().startswith(("http://", "https://"))


def is_showable(call: dict, today: date) -> tuple[bool, str]:
    """(True, '') or (False, reason). Deadline must be today or later; link must exist."""
    if not has_official_link(call):
        return False, "no official link"
    dl = call_deadline(call)
    if dl is None:
        return False, "no valid deadline"
    if dl < today:
        return False, "deadline passed"
    return True, ""


def untrusted(text, limit: int = 1200) -> str:
    """Text from a call or web page, made safe to place inside our <call> tags."""
    s = re.sub(r"[<>]", " ", str(text or ""))
    s = re.sub(r"\s+", " ", s).strip()
    return s[:limit]


def strip_urls(text, limit: int = 600) -> str:
    """AI text for display: links removed (the only links shown come from code)."""
    s = _URL.sub("[link removed]", str(text or ""))
    return re.sub(r"\s+", " ", s).strip()[:limit]
