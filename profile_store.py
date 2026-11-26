"""NGO profile: validation and JSON save/load in data/profiles/. No Streamlit, no API calls.

Real profiles hold private data (names, budgets, funding), so everything in data/profiles/ is
git-ignored except the made-up example. Only `focus_keywords()` output may leave the app (as search
keywords): never names, budgets or documents.
"""
from __future__ import annotations

import json
import os
import re
import unicodedata
from datetime import date
from pathlib import Path

from funding_gap import DEFAULT_LEAD_MONTHS, MAX_LEAD_MONTHS, FundingGapError, clean_grants, is_blank, parse_date
from i18n import mark, t

PROFILE_DIR = Path(__file__).resolve().parent / "data" / "profiles"
EXAMPLE_SLUG = "example_ngo_catalonia"  # committed, fictional; never overwritten by the app
LEGAL_FORMS = ("association", "foundation", "other")
# Step F5: what funding the NGO is looking for. Fixed values, so the AI and the code can rely on them.
USES = ("running_costs", "staff", "equipment", "programme", "research", "training", "emergency")   # what the money is for
LEGACY_TYPE_TO_USES = {"project": ["programme"], "running": ["running_costs"], "equipment": ["equipment"], "open": []}
PARTNERS = ("maybe", "yes", "no")
NOTE_LIMIT = 300
MIN_YEAR = 1800
DEFAULT_NEEDS = {"uses": [], "amount": None, "need_by": None, "project_budget": None, "cofunding_amount": None,
                 "partners": "maybe", "note": ""}
VERSION = 1


class ProfileError(ValueError):
    """Wrong profile data or an unusable file; the message is meant for the user."""


def empty_profile() -> dict:
    return {"version": VERSION, "name": "", "mission": "", "region": "", "legal_form": "association",
            "provinces": [], "municipality": "", "year_founded": None, "staff": 0, "volunteers": 0, "annual_budget": 0.0, "beneficiaries": "",
            "focus_areas": [], "project_idea": "", "funding": [], "lead_months": DEFAULT_LEAD_MONTHS,
            "funding_needs": dict(DEFAULT_NEEDS)}


def slugify(name: str) -> str:
    """'Associació Camins Oberts!' -> 'associacio_camins_oberts'. Safe as a file name (no slashes, no dots)."""
    text = unicodedata.normalize("NFKD", name or "").encode("ascii", "ignore").decode()
    slug = re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")[:60]
    if not slug:
        raise ProfileError(t("Give the profile a name made of letters or numbers."))
    return slug


def parse_list(text) -> list[str]:
    """'a, b ,, A' -> ['a', 'b'] (also accepts a list)."""
    parts = text if isinstance(text, list) else str(text or "").replace("\n", ",").split(",")
    seen: dict[str, str] = {}
    for p in parts:
        p = str(p).strip()
        if p:
            seen.setdefault(p.lower(), p)
    return list(seen.values())


def _count(v, what: str) -> int:
    try:
        n = float(v)
        if isinstance(v, bool) or n != n or n < 0 or n != int(n):
            raise ValueError
        return int(n)
    except (TypeError, ValueError, OverflowError):
        raise ProfileError(t("{what} must be a whole number, 0 or more.", what=t(what))) from None


def normalise_needs(raw) -> dict:
    """The 'what funding are you looking for' section. A missing section (an old profile) or a missing field gets the
    default; an unknown choice falls back to the default; an amount must be a number, 0 or more (empty = none)."""
    raw = raw if isinstance(raw, dict) else {}
    out = dict(DEFAULT_NEEDS)
    v = str(raw.get("partners") or "").strip().lower()
    out["partners"] = v if v in PARTNERS else DEFAULT_NEEDS["partners"]
    uses = raw.get("uses")
    if uses is None:                                   # an old profile: one "type" instead of the list
        uses = LEGACY_TYPE_TO_USES.get(str(raw.get("type") or "").strip().lower(), [])
    if isinstance(uses, str):
        uses = [uses]
    wanted = {str(u).strip().lower() for u in uses if isinstance(u, str)} if isinstance(uses, (list, tuple)) else set()
    out["uses"] = [u for u in USES if u in wanted]
    for key, what in (("amount", mark("amount you are looking for")), ("project_budget", mark("total project budget")),
                      ("cofunding_amount", mark("co-funding you can contribute"))):
        value = raw.get(key)
        if is_blank(value):
            continue
        try:
            n = float(value)
            if isinstance(value, bool) or n != n or n < 0 or n == float("inf"):
                raise ValueError
        except (TypeError, ValueError):
            raise ProfileError(t("The {what} must be a number, 0 or more.", what=t(what))) from None
        out[key] = n or None                 # 0 means "not set" (the amount: the budget is used instead)
    out["note"] = " ".join(str(raw.get("note") or "").split())[:NOTE_LIMIT]
    try:
        d = parse_date(raw.get("need_by"))
    except FundingGapError:
        raise ProfileError(t("The date you need the money by is not a valid date (use YYYY-MM-DD).")) from None
    out["need_by"] = d.isoformat() if d else None
    return out


def cofunding_percent(needs: dict | None) -> float | None:
    """Co-funding as a share of the total project budget, in percent (calculated, never typed). None until both are given."""
    n = needs or {}
    try:
        budget, co = float(n.get("project_budget") or 0), float(n.get("cofunding_amount") or 0)
    except (TypeError, ValueError):
        return None
    return round(100 * co / budget, 1) if budget > 0 and co > 0 else None


def needs_are_default(needs: dict | None) -> bool:
    return normalise_needs(needs) == DEFAULT_NEEDS


def normalise(raw: dict) -> dict:
    """Validate and complete a profile dict (missing fields get defaults). Raises ProfileError."""
    if not isinstance(raw, dict):
        raise ProfileError(t("A profile must be a JSON object."))
    p = empty_profile()
    for key in ("name", "mission", "region", "beneficiaries", "project_idea"):
        p[key] = str(raw.get(key) or "").strip()
    p["provinces"] = parse_list(raw.get("provinces"))
    p["municipality"] = " ".join(str(raw.get("municipality") or "").split())[:120]
    year = raw.get("year_founded")
    p["year_founded"] = None
    if not is_blank(year) and year != 0:
        try:
            y = float(year)
            if isinstance(year, bool) or y != int(y) or not MIN_YEAR <= y <= date.today().year:
                raise ValueError
        except (TypeError, ValueError, OverflowError):
            raise ProfileError(t("The year founded must be a year between {low} and {high}.", low=MIN_YEAR,
                                 high=date.today().year)) from None
        p["year_founded"] = int(y)
    legal = str(raw.get("legal_form") or "association").strip().lower()
    p["legal_form"] = legal if legal in LEGAL_FORMS else "other"
    p["staff"] = _count(raw.get("staff", 0), mark("Staff"))
    p["volunteers"] = _count(raw.get("volunteers", 0), mark("Volunteers"))
    try:
        budget = float(raw.get("annual_budget", 0) or 0)
        if isinstance(raw.get("annual_budget"), bool) or budget != budget or budget < 0 or budget == float("inf"):
            raise ValueError
    except (TypeError, ValueError):
        raise ProfileError(t("The annual budget must be a number, 0 or more.")) from None
    p["annual_budget"] = budget
    p["focus_areas"] = parse_list(raw.get("focus_areas"))
    lead = raw.get("lead_months", DEFAULT_LEAD_MONTHS)
    if isinstance(lead, bool) or not isinstance(lead, int) or not 0 <= lead <= MAX_LEAD_MONTHS:
        raise ProfileError(t("The lead time must be a whole number of months between 0 and {max}.", max=MAX_LEAD_MONTHS))
    p["lead_months"] = lead
    p["funding_needs"] = normalise_needs(raw.get("funding_needs"))
    funding = raw.get("funding") or []
    if not isinstance(funding, list):
        raise ProfileError(t("'funding' must be a list of grants."))
    _, errors = clean_grants(funding)   # same rules as the funding-gap table
    if errors:
        raise ProfileError(t("Funding list: ") + " ".join(errors))
    p["funding"] = [{"name": str(r.get("name") or "").strip(), "amount": r.get("amount"),
                     "start": _iso(r.get("start")), "end": _iso(r.get("end"))}
                    for r in funding if isinstance(r, dict) and not all(is_blank(r.get(k)) for k in ("name", "amount", "start", "end"))]
    return p


def _iso(v) -> str | None:
    if is_blank(v):
        return None
    return v.isoformat() if hasattr(v, "isoformat") else str(v)


MIN_FIELDS = ("mission", "region", "focus_areas", "amount")   # what Search and Rank need (Iteration 1)


def missing_for_search(profile: dict) -> list[str]:
    """Which of MIN_FIELDS are still empty in a profile as typed (not yet validated). 'amount' is satisfied by the annual
    budget or by the amount the NGO is looking for. An empty list means Search and Rank may run."""
    def num(v) -> float:
        try:
            return float(v or 0)
        except (TypeError, ValueError):
            return 0.0
    missing = []
    if is_blank(profile.get("mission")):
        missing.append("mission")
    if is_blank(profile.get("region")):
        missing.append("region")
    if not parse_list(profile.get("focus_areas")):
        missing.append("focus_areas")
    if num(profile.get("annual_budget")) <= 0 and num((profile.get("funding_needs") or {}).get("amount")) <= 0:
        missing.append("amount")
    return missing


def focus_keywords(profile: dict) -> str:
    """The only part of the profile that may go into a search: focus areas as comma-separated keywords."""
    return ", ".join(parse_list(profile.get("focus_areas")))


# ---------------------------------------------------------------------------- files


def list_profiles(directory: Path | None = None) -> list[str]:
    d = directory or PROFILE_DIR
    return sorted(p.stem for p in d.glob("*.json")) if d.is_dir() else []


MAX_UPLOAD_BYTES = 1024 * 1024   # 1 MB, the same limit the upload box shows (a profile is a few KB)


def dumps(profile: dict) -> str:
    """The validated profile as JSON text (for the download button). Raises ProfileError if it is not valid yet."""
    return json.dumps(normalise(profile), ensure_ascii=False, indent=2)


def loads(data) -> dict:
    """A profile from uploaded JSON (bytes or text): size-capped, parsed, validated. Raises ProfileError."""
    raw = data.encode("utf-8") if isinstance(data, str) else bytes(data or b"")
    if len(raw) > MAX_UPLOAD_BYTES:
        raise ProfileError(t("That file is too big to be a profile (the limit is 1 MB)."))
    try:
        parsed = json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        raise ProfileError(t("That file is not a valid profile: it is not readable JSON.")) from None
    if not isinstance(parsed, dict):
        raise ProfileError(t("That file is not a valid profile: a profile is a JSON object."))
    return normalise(parsed)


def save_profile(profile: dict, name: str | None = None, directory: Path | None = None) -> Path:
    """Validate and save under data/profiles/<slug>.json (atomic write). Refuses the example's name.
    Online, saving on the server is switched off: other testers share it (use dumps() / the download button)."""
    if directory is None:
        from online import is_online
        if is_online():
            raise ProfileError(t("Profiles are not saved on the server when the app runs online. "
                                 "Use 'Download my profile' and upload it next time."))
    d = directory or PROFILE_DIR
    p = normalise(profile)
    slug = slugify(name or p["name"])
    if slug == EXAMPLE_SLUG:
        raise ProfileError(t("The example profile cannot be overwritten. Save under another name."))
    p["name"] = p["name"] or name or slug
    try:
        d.mkdir(parents=True, exist_ok=True)
        path = d / f"{slug}.json"
        tmp = d / f"{slug}.{os.getpid()}.tmp"
        tmp.write_text(json.dumps(p, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, path)
    except OSError as e:
        raise ProfileError(t("Could not save the profile ({reason}).", reason=e.strerror or t("file error"))) from e
    return path


def load_profile(slug: str, directory: Path | None = None) -> dict:
    d = directory or PROFILE_DIR
    if not re.fullmatch(r"[a-z0-9_]+", slug or ""):
        raise ProfileError(t("Not a valid profile name."))
    path = d / f"{slug}.json"
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise ProfileError(t("Profile '{slug}' was not found.", slug=slug)) from None
    except (OSError, ValueError) as e:
        raise ProfileError(t("Profile '{slug}' could not be read: the file is damaged.", slug=slug)) from e
    return normalise(raw)
