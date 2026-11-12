"""Spanish BDNS (Base de Datos Nacional de Subvenciones): search, detail and filters.

Pipeline (see docs/data-sources.md):
    search -> detail per candidate -> code filters -> (later) AI ranking

Rules enforced here, in code and never by an AI or an API flag:
  * "open" means fechaFinSolicitud >= today; the API's `abierto` flag is ignored.
  * only competitive calls (tipoConvocatoria contains "competitiva").
  * cancelled calls ("ANULADA") are dropped.
  * every call shown has an official link; no end date -> "verify" (separate list).
  * call texts are untrusted data: they are only displayed, never interpreted.
Only keywords and filters are sent to the API, never private NGO data.
"""
from __future__ import annotations

import json
import re
import time
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

import requests

BASE = "https://www.infosubvenciones.es/bdnstrans"
HEADERS = {"Accept": "application/json", "User-Agent": "Mozilla/5.0"}
TIMEOUT = 30
PAUSE_SECONDS = 0.2
SAMPLE_DIR = Path(__file__).resolve().parent.parent / "data" / "bdns"
NONPROFIT_BENEFICIARY_ID = 2
NATIONAL_CODE = "ES"
DEFAULT_REGION_CODES = (NATIONAL_CODE, "ES51")  # national + Catalonia

_detail_cache: dict[str, dict] = {}


class BDNSError(Exception):
    """BDNS is unreachable, answered with an error, or returned unusable data."""


# --------------------------------------------------------------------------- API


def _get(path: str, **params) -> dict | list:
    try:
        r = requests.get(BASE + path, params={"vpd": "GE", **params}, headers=HEADERS, timeout=TIMEOUT)
        r.raise_for_status()
        return r.json()
    except requests.Timeout as e:
        raise BDNSError("BDNS did not answer in time. Try again in a moment.") from e
    except requests.HTTPError as e:
        raise BDNSError(f"BDNS returned an error (HTTP {e.response.status_code}).") from e
    except (requests.RequestException, ValueError) as e:
        raise BDNSError("Could not reach BDNS or read its answer.") from e


def _read_sample(name: str):
    try:
        return json.loads((SAMPLE_DIR / name).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise BDNSError(f"Sample data file data/bdns/{name} is missing or unreadable.") from e


def format_date(d: date) -> str:
    """BDNS wants dd/mm/yyyy; ISO dates give HTTP 400."""
    return d.strftime("%d/%m/%Y")


def search(keywords: str, since: date, beneficiary: int = NONPROFIT_BENEFICIARY_ID,
           region_id: int | None = None, pages: int = 2, page_size: int = 50,
           offline: bool = False) -> list[dict]:
    """Return raw search results (no deadline or call type yet: those need get_detail).

    offline=True returns the saved sample search (always the keyword "discapacidad").
    """
    if offline:
        return _read_sample("search_discapacidad.json")["content"]
    results: list[dict] = []
    for page in range(pages):
        params = {"page": page, "pageSize": page_size,
                  "fechaDesde": format_date(since), "tiposBeneficiario": beneficiary}
        if keywords.strip():  # no keyword = browse by region only
            params["descripcion"] = keywords.strip()
        if region_id is not None:
            params["regiones"] = region_id  # numeric id from /api/regiones, not "ES51"
        data = _get("/api/convocatorias/busqueda", **params)
        if not isinstance(data, dict) or "content" not in data:
            raise BDNSError("BDNS returned an unexpected search answer.")
        results += data["content"]
        if len(data["content"]) < page_size:
            break
        time.sleep(PAUSE_SECONDS)
    return results


def get_detail(num_conv: str, offline: bool = False) -> dict:
    """Detail of one call. Cached in memory; a short pause precedes each live request."""
    key = ("offline:" if offline else "live:") + str(num_conv)
    if key in _detail_cache:
        return _detail_cache[key]
    if offline:
        detail = _read_sample(f"detail/{num_conv}.json")
    else:
        time.sleep(PAUSE_SECONDS)
        detail = _get("/api/convocatorias", numConv=num_conv)
    if not isinstance(detail, dict):
        raise BDNSError(f"BDNS returned an unexpected detail for call {num_conv}.")
    _detail_cache[key] = detail
    return detail


def load_regions(offline: bool = False) -> list[dict]:
    """Flat list of {id, code, name} for the region dropdown (Spain, communities, provinces)."""
    tree = _read_sample("regiones.json") if offline else _get("/api/regiones")
    flat: list[dict] = []

    def walk(nodes):
        for n in nodes:
            code, _, name = n["descripcion"].partition(" - ")
            flat.append({"id": n["id"], "code": code.strip(), "name": name.strip() or code.strip()})
            walk(n.get("children", []))

    walk(tree)
    return flat


# ----------------------------------------------------------------------- filters


def is_competitive(detail: dict) -> bool:
    return "competitiva" in (detail.get("tipoConvocatoria") or "").lower()


def is_for_nonprofits(detail: dict) -> bool:
    for b in detail.get("tiposBeneficiarios") or []:
        text = (b.get("descripcion") or "").upper()
        if "JURÍDICAS" in text and "NO DESARROLLAN" in text:
            return True
    return False


def is_cancelled(detail: dict) -> bool:
    return "ANULADA" in (detail.get("descripcion") or "").upper()


def parse_date(value) -> date | None:
    """YYYY-MM-DD -> date; anything else (None, '', junk) -> None."""
    if not value or not isinstance(value, str):
        return None
    try:
        return datetime.strptime(value.strip()[:10], "%Y-%m-%d").date()
    except ValueError:
        return None


def deadline_status(detail: dict, today: date) -> str:
    """'open' (end date today or later), 'closed', or 'unknown' (no usable end date)."""
    end = parse_date(detail.get("fechaFinSolicitud"))
    if end is None:
        return "unknown"
    return "open" if end >= today else "closed"


def clean_url(raw) -> str | None:
    """Normalise messy link fields: spaces, missing https://, upper-case hosts, text around a URL."""
    if not raw or not isinstance(raw, str):
        return None
    raw = raw.strip()
    m = re.search(r"https?://[^\s)\]]+", raw, flags=re.I)
    if m:
        url = m.group(0)
    elif re.fullmatch(r"(www\.|sede\.)?[\w-]+(\.[\w-]+)+(/\S*)?", raw, flags=re.I):
        url = "https://" + raw
    else:
        return None  # free text such as "Sede electrónica del Ayuntamiento"
    scheme, rest = url.split("://", 1)
    host, sep, path = rest.partition("/")
    return f"{scheme.lower()}://{host.lower()}{sep}{path}"


def bdns_page(detail: dict) -> str | None:
    code = detail.get("codigoBDNS")
    return f"{BASE}/GE/es/convocatorias/{code}" if code else None


def best_link(detail: dict) -> tuple[str | None, str]:
    """Official link and where it came from: 'sede', 'bases' or 'bdns' (the official BDNS page)."""
    for field_name, label in (("sedeElectronica", "sede"), ("urlBasesReguladoras", "bases")):
        url = clean_url(detail.get(field_name))
        if url:
            return url, label
    url = bdns_page(detail)
    return (url, "bdns") if url else (None, "none")


def region_codes(detail: dict) -> list[str]:
    """['ES511 - Barcelona', 'ES - ESPAÑA '] -> ['ES511', 'ES']"""
    return [(r.get("descripcion") or "").split(" - ")[0].strip().upper() for r in detail.get("regiones") or []]


def region_ok(detail: dict, allowed: tuple[str, ...] | list[str] | None) -> bool:
    """Keep national calls plus calls whose region code starts with an allowed code
    (e.g. 'ES51' matches Catalonia and its provinces ES511..ES514). allowed=None keeps all."""
    if allowed is None:
        return True
    allowed = [a.upper() for a in allowed] + [NATIONAL_CODE]
    for code in region_codes(detail):
        if code == NATIONAL_CODE or any(a != NATIONAL_CODE and code.startswith(a) for a in allowed):
            return True
    return False


# ---------------------------------------------------------------------- pipeline


def to_call(detail: dict, today: date) -> dict:
    """Small, display-ready dict for one call (a view of the detail, nothing invented)."""
    link, link_source = best_link(detail)
    organo = detail.get("organo") or {}
    return {
        "bdns_code": detail.get("codigoBDNS"),
        "title": (detail.get("descripcion") or "").strip(),
        "body": organo.get("nivel3") or organo.get("nivel2") or organo.get("nivel1") or "",
        "regions": [(r.get("descripcion") or "").strip() for r in detail.get("regiones") or []],
        "budget": detail.get("presupuestoTotal"),
        "start_date": detail.get("fechaInicioSolicitud"),
        "end_date": detail.get("fechaFinSolicitud"),
        "deadline_status": deadline_status(detail, today),
        "link": link,
        "link_source": link_source,
        # the BDNS page is official but is not the call's own site: the user must check it
        "verify_link": link_source == "bdns",
        "type": detail.get("tipoConvocatoria"),
        "theme": detail.get("descripcionFinalidad"),
    }


@dataclass
class SearchResult:
    open_calls: list[dict] = field(default_factory=list)    # deadline in the future
    verify_calls: list[dict] = field(default_factory=list)  # no usable end date: shown separately
    removed: Counter = field(default_factory=Counter)       # reason -> count
    searched: int = 0                                       # candidates returned by the search


def filter_details(details: list[dict], today: date,
                   regions: tuple[str, ...] | list[str] | None = DEFAULT_REGION_CODES) -> SearchResult:
    """Apply the code filters. Each call is counted under the first filter that removes it."""
    out = SearchResult(searched=len(details))
    for d in details:
        if is_cancelled(d):
            out.removed["cancelled"] += 1
        elif not is_competitive(d):
            out.removed["not competitive (direct grant)"] += 1
        elif not is_for_nonprofits(d):
            out.removed["not for non-profits"] += 1
        elif not region_ok(d, regions):
            out.removed["other region"] += 1
        elif best_link(d)[0] is None:
            out.removed["no official link"] += 1
        else:
            status = deadline_status(d, today)
            if status == "closed":
                out.removed["deadline passed"] += 1
            elif status == "open":
                out.open_calls.append(to_call(d, today))
            else:
                out.verify_calls.append(to_call(d, today))
    out.open_calls.sort(key=lambda c: c["end_date"])  # soonest deadline first
    return out


def parse_keywords(text: str | list[str] | None) -> list[str]:
    """'discapacidad, inclusión ,' -> ['discapacidad', 'inclusión'] (trimmed, no empties, no duplicates)."""
    parts = text if isinstance(text, list) else (text or "").split(",")
    seen: dict[str, str] = {}
    for p in parts:
        p = p.strip()
        if p:
            seen.setdefault(p.lower(), p)
    return list(seen.values())


def find_calls(keywords: str | list[str] | None, since: date, today: date | None = None,
               regions: tuple[str, ...] | list[str] | None = DEFAULT_REGION_CODES,
               pages: int = 4, offline: bool = False,
               region_ids: list[int] | None = None, progress=None) -> SearchResult:
    """Full pipeline: search, detail per candidate, filters.

    keywords: comma-separated text or a list; one search per keyword, merged without duplicates.
    No keyword: one search per id in region_ids (region-only browsing); without either, error.
    pages: pages of 50 to read per search. A failing detail request is counted as
    'detail unavailable' instead of stopping the whole search. progress(done, total) is optional.
    """
    today = today or date.today()
    kws = parse_keywords(keywords)
    if kws:
        searches = [dict(keywords=k) for k in kws]
    elif region_ids:
        searches = [dict(keywords="", region_id=r) for r in region_ids]
    else:
        raise BDNSError("Enter at least one keyword or choose a region.")

    candidates: dict[str, dict] = {}  # numeroConvocatoria -> search row (merge, no duplicates)
    for sp in searches:
        for c in search(sp["keywords"], since, region_id=sp.get("region_id"), pages=pages, offline=offline):
            candidates.setdefault(str(c["numeroConvocatoria"]), c)

    details, failed = [], 0
    for n, num in enumerate(candidates, 1):
        try:
            details.append(get_detail(num, offline=offline))
        except BDNSError:
            failed += 1
        if progress:
            progress(n, len(candidates))
    result = filter_details(details, today, regions)
    result.searched = len(candidates)
    if failed:
        result.removed["detail unavailable"] += failed
    return result
