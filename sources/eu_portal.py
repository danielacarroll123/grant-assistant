"""EU Funding & Tenders Portal: search and filters (see docs/data-sources.md, section 2).

The portal's own website uses a public search endpoint (public key "SEDIA", no registration).
It is not officially documented, so a saved sample lives in data/eu/.

Rules enforced here, in code and never by an AI or an API flag:
  * open = at least one deadline today or later; the API status code is only a first pre-filter
    (calls labelled "open" with 2022-2023 deadlines exist and are dropped).
  * only calls of the NGO-relevant programmes (CERV-, ERASMUS-, CREA-CULT-, CREA-CROSS-, LIFE-, AMIF-, SOCPL-, EU4H-).
  * no deadline listed (e.g. forthcoming calls) -> "verify" list, never silently open.
  * every call shown has an official ec.europa.eu link.
  * call texts are untrusted data: only displayed, never interpreted.
Only keywords are sent to the API, never private NGO data.
"""
from __future__ import annotations

import json
import re
import time
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from urllib.parse import urlparse

import requests

from i18n import mark, t

URL = "https://api.tech.ec.europa.eu/search-api/prod/rest/search"
API_KEY = "SEDIA"  # public key used by the portal's own website
TIMEOUT = 40
PAUSE_SECONDS = 0.2
SAMPLE_DIR = Path(__file__).resolve().parent.parent / "data" / "eu"
SAMPLE_FILE = "search_social_inclusion.json"
SAMPLE_ALL_FILE = "search_all.json"  # text="***": every open + forthcoming topic
BROWSE_TEXT = "***"

TYPE_TOPIC = "1"  # "topic" = an individual call for proposals
STATUS_FORTHCOMING = "31094501"
STATUS_OPEN = "31094502"
# Programmes that fit NGOs. To confirm with the team (proposed list in docs/data-sources.md).
PROGRAMME_PREFIXES = ("CERV-", "ERASMUS-", "CREA-CULT-", "CREA-CROSS-", "LIFE-", "AMIF-", "SOCPL-", "EU4H-")
# Team decision 12 Nov 2026: CREA-MEDIA- (film, TV, video games) is not for social NGOs, so only
# the CREA-CULT- and CREA-CROSS- strands are kept.
OFFICIAL_HOST_SUFFIX = "europa.eu"


class EUPortalError(Exception):
    """The EU portal is unreachable, answered with an error, or returned unusable data."""


# --------------------------------------------------------------------------- API


def ping(timeout: float = 8.0) -> tuple[bool, str, float]:
    """Is the EU portal's search reachable from here? (ok, readable message, seconds). One tiny request."""
    t0 = time.monotonic()
    try:
        files = {"query": ("blob", json.dumps({"bool": {"must": [{"terms": {"type": [TYPE_TOPIC]}}]}}), "application/json"),
                 "languages": ("blob", json.dumps(["en"]), "application/json")}
        r = requests.post(URL, params={"apiKey": API_KEY, "text": "***", "pageSize": 1, "pageNumber": 1},
                          files=files, timeout=timeout)
        r.raise_for_status()
        if not isinstance(r.json().get("results"), list):
            return False, t("The EU portal returned an unexpected answer."), time.monotonic() - t0
        return True, t("The EU portal answers."), time.monotonic() - t0
    except requests.Timeout:
        return False, t("The EU portal did not answer in time."), time.monotonic() - t0
    except requests.HTTPError as ex:
        return False, t("The EU portal returned an error (HTTP {status}).", status=ex.response.status_code), time.monotonic() - t0
    except (requests.RequestException, ValueError, AttributeError):
        return False, t("Could not reach the EU portal or read its answer."), time.monotonic() - t0


def _post(text: str, page: int, page_size: int) -> dict:
    query = {"bool": {"must": [{"terms": {"type": [TYPE_TOPIC]}},
                               {"terms": {"status": [STATUS_FORTHCOMING, STATUS_OPEN]}}]}}
    files = {"query": ("blob", json.dumps(query), "application/json"),
             "languages": ("blob", json.dumps(["en"]), "application/json")}
    try:
        r = requests.post(URL, params={"apiKey": API_KEY, "text": text, "pageSize": page_size,
                                       "pageNumber": page}, files=files, timeout=TIMEOUT)
        r.raise_for_status()
        data = r.json()
    except requests.Timeout as e:
        raise EUPortalError(t("The EU portal did not answer in time. Try again in a moment.")) from e
    except requests.HTTPError as e:
        raise EUPortalError(t("The EU portal returned an error (HTTP {status}).", status=e.response.status_code)) from e
    except (requests.RequestException, ValueError) as e:
        raise EUPortalError(t("Could not reach the EU portal or read its answer.")) from e
    if not isinstance(data, dict) or not isinstance(data.get("results"), list):
        raise EUPortalError(t("The EU portal returned an unexpected search answer."))
    return data


def search(text: str, pages: int = 25, page_size: int = 50, offline: bool = False) -> list[dict]:
    """Raw results for one keyword text ('***' = browse everything).
    offline=True returns a saved sample: all calls for '***', otherwise the 'social inclusion' search."""
    if offline:
        name = SAMPLE_ALL_FILE if text == BROWSE_TEXT else SAMPLE_FILE
        try:
            return json.loads((SAMPLE_DIR / name).read_text(encoding="utf-8"))["results"]
        except (OSError, ValueError, KeyError) as e:
            raise EUPortalError(t("Sample data file data/eu/{name} is missing or unreadable.", name=name)) from e
    results: list[dict] = []
    for page in range(1, pages + 1):  # pageNumber starts at 1
        data = _post(text, page, page_size)
        results += data["results"]
        if len(data["results"]) < page_size or len(results) >= (data.get("totalResults") or 0):
            break
        time.sleep(PAUSE_SECONDS)
    return results


# ----------------------------------------------------------------------- helpers


def first(meta: dict, key: str):
    """Metadata values come wrapped in lists: unwrap them. Missing or empty -> None."""
    v = meta.get(key)
    if isinstance(v, list):
        return v[0] if v else None
    return v


def parse_date(value) -> date | None:
    """'2027-09-23T00:00:00.000+0000' or '2027-09-23' -> date; anything else -> None."""
    if not value or not isinstance(value, str):
        return None
    try:
        return datetime.strptime(value.strip()[:10], "%Y-%m-%d").date()
    except ValueError:
        return None


def deadlines(meta: dict) -> list[date]:
    """All usable deadlines (two-stage calls have two), sorted."""
    raw = meta.get("deadlineDate") or []
    raw = raw if isinstance(raw, list) else [raw]
    return sorted(d for d in (parse_date(v) for v in raw) if d)


def deadline_status(dls: list[date], today: date) -> str:
    """'open' (some deadline today or later), 'closed' (all passed) or 'unknown' (none listed)."""
    if not dls:
        return "unknown"
    return "open" if max(dls) >= today else "closed"


def programme_ok(identifier: str | None, prefixes: tuple[str, ...] = PROGRAMME_PREFIXES) -> bool:
    return bool(identifier) and identifier.upper().startswith(prefixes)


def official_link(result: dict, meta: dict) -> str | None:
    """The portal's topic page, only if it is an https page on an europa.eu host."""
    for raw in (first(meta, "url"), result.get("url")):
        if isinstance(raw, str):
            u = urlparse(raw.strip())
            host = (u.hostname or "").lower()
            if u.scheme == "https" and (host == OFFICIAL_HOST_SUFFIX or host.endswith("." + OFFICIAL_HOST_SUFFIX)):
                return raw.strip()
    return None


def _grant_size(meta: dict) -> dict:
    """Min/max grant and expected number of grants, if the budget overview is readable."""
    out = {"min_grant": None, "max_grant": None, "expected_grants": None}
    try:
        b = json.loads(first(meta, "budgetOverview") or "{}")
        actions = [a for lst in b.get("budgetTopicActionMap", {}).values() for a in lst]
        a = actions[0]
        # the portal uses 0 for "not stated": report None instead of a misleading €0
        out["min_grant"] = a.get("minContribution") or None
        out["max_grant"] = a.get("maxContribution") or None
        out["expected_grants"] = a.get("expectedGrants") or None
    except (ValueError, TypeError, IndexError, AttributeError):
        pass
    return out


# ---------------------------------------------------------------------- pipeline


def to_call(result: dict, today: date) -> dict:
    """Small, display-ready dict for one call (a view of the result, nothing invented)."""
    meta = result.get("metadata") or {}
    dls = deadlines(meta)
    upcoming = [d for d in dls if d >= today]
    ident = first(meta, "identifier") or ""
    start = parse_date(first(meta, "startDate"))
    return {
        "id": ident,
        "programme": ident.split("-")[0] if ident else "",
        "title": (first(meta, "title") or result.get("summary") or "").strip(),
        "call_title": first(meta, "callTitle"),
        "type_of_action": first(meta, "typesOfAction"),
        "start_date": start.isoformat() if start else None,
        "deadlines": [d.isoformat() for d in dls],
        "next_deadline": upcoming[0].isoformat() if upcoming else None,
        "deadline_status": deadline_status(dls, today),
        "portal_status": {STATUS_OPEN: "open", STATUS_FORTHCOMING: "forthcoming"}.get(first(meta, "status"), "?"),
        "link": official_link(result, meta),
        "topics": [t for t in (meta.get("tags") or []) + (meta.get("keywords") or []) if isinstance(t, str)],
        "keyword_match": None,  # set by find_calls when the user gave keywords
        **_grant_size(meta),
    }


REMOVAL_REASONS = (mark("other programme (e.g. research)"), mark("no official link"), mark("deadline passed"),
                   mark("for universities, schools or training providers"), mark("remembrance (history and memory projects)"))


def reason_text(reason: str) -> str:
    return t(reason)


@dataclass
class EUResult:
    open_calls: list[dict] = field(default_factory=list)    # a deadline in the future
    verify_calls: list[dict] = field(default_factory=list)  # no deadline listed (often forthcoming)
    removed: Counter = field(default_factory=Counter)
    searched: int = 0                                       # distinct results returned by the searches
    queries: list[str] = field(default_factory=list)


# Actions meant for universities, schools and VET providers (identifier fragments; the portal's own naming)
EDUCATION_PROVIDER_ACTIONS = ("-JMO-", "-EMJM", "EUR-UNIV", "-EUED", "TEACH-ACA", "-COVE-", "-CB-VET", "VIRT-EXCH", "-CBHE")
REMEMBRANCE_ACTIONS = ("CITIZENS-REM",)


def is_for_education_providers(ident: str, meta: dict) -> bool:
    """Jean Monnet, Erasmus Mundus, European Universities, European Degree, Teacher Academies, Centres of Vocational
    Excellence, Capacity Building in VET and in Higher Education, Virtual Exchanges: an NGO is not an eligible applicant.
    From the identifier and the title, in code."""
    text = " ".join([ident or "", first(meta, "title") or "", first(meta, "callTitle") or ""])
    up = text.upper()
    return any(f in up for f in EDUCATION_PROVIDER_ACTIONS) or "higher education" in text.lower() or "higher-education" in text.lower()


_EDUCATION_WORDS = ("univers", "school", "escola", "escuela", "colegio", "college", "institut", "vocational", "formación profesional",
                    "formació professional")
_MEMORY_WORDS = ("histor", "memor", "memòr", "remembr", "holocaust", "genocid")


def is_education_provider(profile: dict) -> bool:
    """University, school or VET provider: the name or the legal form says so. Only then are the EU actions meant for them shown."""
    return any(w in f"{profile.get('name', '')} {profile.get('legal_form', '')}".lower() for w in _EDUCATION_WORDS)


def works_on_remembrance(profile: dict) -> bool:
    """The profile mentions history, memory or remembrance: only then are the CERV remembrance calls shown."""
    text = " ".join(str(profile.get(k) or "") for k in ("name", "mission", "project_idea", "beneficiaries")) + " " + " ".join(profile.get("focus_areas") or [])
    return any(w in text.lower() for w in _MEMORY_WORDS)


def is_remembrance(ident: str) -> bool:
    return any(f in (ident or "").upper() for f in REMEMBRANCE_ACTIONS)


def filter_results(results: list[dict], today: date,
                   prefixes: tuple[str, ...] = PROGRAMME_PREFIXES, education_providers: bool = False,
                   remembrance: bool = False) -> EUResult:
    """Apply the code filters. Each call is counted under the first filter that removes it."""
    out = EUResult(searched=len(results))
    for r in results:
        meta = r.get("metadata") or {}
        ident = first(meta, "identifier")
        if not programme_ok(ident, prefixes):
            out.removed["other programme (e.g. research)"] += 1
        elif not education_providers and is_for_education_providers(ident, meta):
            out.removed["for universities, schools or training providers"] += 1
        elif not remembrance and is_remembrance(ident):
            out.removed["remembrance (history and memory projects)"] += 1
        elif official_link(r, meta) is None:
            out.removed["no official link"] += 1
        else:
            call = to_call(r, today)
            if call["deadline_status"] == "closed":
                out.removed["deadline passed"] += 1
            elif call["deadline_status"] == "open":
                out.open_calls.append(call)
            else:
                out.verify_calls.append(call)
    out.open_calls.sort(key=lambda c: c["next_deadline"])  # soonest deadline first
    return out


def parse_keywords(text: str | list[str] | None) -> list[str]:
    parts = text if isinstance(text, list) else (text or "").split(",")
    seen: dict[str, str] = {}
    for p in parts:
        if p.strip():
            seen.setdefault(p.strip().lower(), p.strip())
    return list(seen.values())


STEM_LETTERS = 5
_NOT_A_STEM_MATCH = {"including", "included", "includes", "include"}      # would match every "inclu..." keyword


def _word_matches(word: str, tokens: set[str]) -> bool:
    """A keyword word matches a word of the call when that word STARTS with the keyword word's first 5 letters
    ('disab' = disability, disabled, disabilities; 'inclu' = inclusion, inclusive), never in the middle of a word.
    Words shorter than 5 letters must be the whole word (plural allowed)."""
    if len(word) < STEM_LETTERS:
        return bool({word, word + "s", word + "es"} & tokens)
    stem = word[:STEM_LETTERS]
    return any(tok.startswith(stem) and tok not in _NOT_A_STEM_MATCH for tok in tokens)


def _tokens(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", text.lower()))


def matches_keywords(call: dict, keywords: list[str]) -> bool:
    """True if every word of at least one keyword matches a word in the call's title, call title or topics by its first
    5 letters at the start of a word (see _word_matches)."""
    tokens = _tokens(" ".join([call["title"], call.get("call_title") or "", *call.get("topics", [])]))
    for k in keywords:
        words = k.lower().split()
        if words and all(_word_matches(w, tokens) for w in words):
            return True
    return False


_LAST_SEGMENT = re.compile(r"-(?:REGION-\w+|CROSS-REGIONAL|[A-Za-z]{1,4})$")
MAX_VARIANT_TAIL_WORDS = 4


def merge_regional_variants(calls: list[dict]) -> list[dict]:
    """One line for calls that are the same action once per region (CB-VET-CA / -WB / -SMC, VIRT-EXCH-SMC / -SSA,
    CBHE-REGION-1 / -5a ...): same identifier apart from the last segment, same next deadline, and titles that share
    their first words and differ only in a short tail (the region). The first call stays (its link) with "variants" =
    the regions. Calls whose titles differ in substance (EU4H-...-PJ-01 / -02) are not merged."""
    groups: dict[str, list[dict]] = {}
    for c in calls:
        m = _LAST_SEGMENT.search(str(c.get("id") or ""))
        key = (str(c["id"])[: m.start()] if m else str(c.get("id"))) + "|" + str(c.get("next_deadline"))
        groups.setdefault(key, []).append(c)
    merged: dict[str, dict] = {}
    for key, members in groups.items():
        if len(members) < 2:
            continue
        words = [re.sub(r"[:]", "", m["title"]).split() for m in members]
        n = 0
        while all(len(w) > n for w in words) and len({w[n].lower() for w in words}) == 1:
            n += 1
        tails = [" ".join(w[n:]).removeprefix("in ").strip() for w in words]
        if n >= 3 and all(tails) and all(len(tl.split()) <= MAX_VARIANT_TAIL_WORDS for tl in tails):
            merged[members[0]["id"]] = {**members[0], "variants": tails}
            for m in members[1:]:
                merged[m["id"]] = None
    out = []
    for c in calls:
        if c["id"] in merged:
            if merged[c["id"]] is not None:
                out.append(merged[c["id"]])
        else:
            out.append(c)
    return out


def find_calls(keywords: str | list[str] | None, today: date | None = None, pages: int = 25,
               offline: bool = False, browse: bool = True,
               prefixes: tuple[str, ...] = PROGRAMME_PREFIXES, education_providers: bool = False,
               remembrance: bool = False) -> EUResult:
    """Full pipeline: one search per keyword (+ a browse of all open/forthcoming calls), merged by
    call identifier, then the code filters.

    Why browse: a keyword search returns mostly Horizon research calls, which the programme filter
    removes (tested live: 'social inclusion' -> 393 hits, none open in an NGO programme), while
    browsing everything finds the NGO-programme calls. Each call gets keyword_match (True/False)
    and matches come first; the AI ranking decides fit later.
    The portal is in English: keywords should be English too.
    """
    today = today or date.today()
    kws = parse_keywords(keywords)
    if not kws and not browse:
        raise EUPortalError(t("Enter at least one keyword for the EU search."))
    texts = kws + ([BROWSE_TEXT] if browse else [])
    merged: dict[str, dict] = {}
    for query in texts:
        for r in search(query, pages=pages, offline=offline):
            ident = first(r.get("metadata") or {}, "identifier") or r.get("reference") or str(len(merged))
            merged.setdefault(ident, r)
    out = filter_results(list(merged.values()), today, prefixes, education_providers, remembrance)
    out.queries = texts
    if kws:
        for c in out.open_calls + out.verify_calls:
            c["keyword_match"] = matches_keywords(c, kws)
        out.open_calls.sort(key=lambda c: (not c["keyword_match"], c["next_deadline"]))
        out.verify_calls.sort(key=lambda c: not c["keyword_match"])
    return out
