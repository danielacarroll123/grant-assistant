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
import os
import re
import threading
import time
import unicodedata
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

import requests

from i18n import mark, t

BASE = "https://www.infosubvenciones.es/bdnstrans"
HEADERS = {"Accept": "application/json", "User-Agent": "Mozilla/5.0"}
TIMEOUT = 30
PAUSE_SECONDS = 0.2          # pause between search pages
MIN_REQUEST_INTERVAL = 0.1   # global gap between detail requests, across all threads
MAX_WORKERS = 4              # parallel detail requests, at most
CACHE_DIR = Path(__file__).resolve().parent.parent / "data" / "cache" / "bdns_detail"  # git-ignored
CACHE_TTL_SECONDS = 24 * 3600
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
        raise BDNSError(t("BDNS did not answer in time. Try again in a moment.")) from e
    except requests.HTTPError as e:
        raise BDNSError(t("BDNS returned an error (HTTP {status}).", status=e.response.status_code)) from e
    except (requests.RequestException, ValueError) as e:
        raise BDNSError(t("Could not reach BDNS or read its answer.")) from e


def ping(timeout: float = 8.0) -> tuple[bool, str, float]:
    """Is BDNS reachable from here? (ok, readable message, seconds). One tiny request, no private data."""
    t0 = time.monotonic()
    try:
        r = requests.get(BASE + "/api/finalidades", params={"vpd": "GE"}, headers=HEADERS, timeout=timeout)
        r.raise_for_status()
        r.json()
        return True, t("BDNS answers."), time.monotonic() - t0
    except requests.Timeout:
        return False, t("BDNS did not answer in time."), time.monotonic() - t0
    except requests.HTTPError as e:
        return False, t("BDNS returned an error (HTTP {status}).", status=e.response.status_code), time.monotonic() - t0
    except (requests.RequestException, ValueError):
        return False, t("Could not reach BDNS or read its answer."), time.monotonic() - t0


def _read_sample(name: str):
    try:
        return json.loads((SAMPLE_DIR / name).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise BDNSError(t("Sample data file data/bdns/{name} is missing or unreadable.", name=name)) from e


def format_date(d: date) -> str:
    """BDNS wants dd/mm/yyyy; ISO dates give HTTP 400."""
    return d.strftime("%d/%m/%Y")


def search(keywords: str, since: date, beneficiary: int = NONPROFIT_BENEFICIARY_ID,
           region_id: int | None = None, pages: int = 2, page_size: int = 50,
           offline: bool = False, finalidad: int | None = None) -> list[dict]:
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
        if finalidad is not None:
            params["finalidad"] = finalidad  # theme id from /api/finalidades (tested: narrows the search)
        data = _get("/api/convocatorias/busqueda", **params)
        if not isinstance(data, dict) or "content" not in data:
            raise BDNSError(t("BDNS returned an unexpected search answer."))
        results += data["content"]
        if len(data["content"]) < page_size:
            break
        time.sleep(PAUSE_SECONDS)
    return results


_rate_lock = threading.Lock()
_last_request = 0.0


def _wait_turn() -> None:
    """Global politeness gate: at most one detail request every MIN_REQUEST_INTERVAL, any thread."""
    global _last_request
    with _rate_lock:
        wait = _last_request + MIN_REQUEST_INTERVAL - time.monotonic()
        if wait > 0:
            time.sleep(wait)
        _last_request = time.monotonic()


def _cache_read(num_conv: str) -> dict | None:
    path = CACHE_DIR / f"{num_conv}.json"
    try:
        if time.time() - path.stat().st_mtime > CACHE_TTL_SECONDS:
            return None
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except (OSError, ValueError):
        return None  # missing, expired or corrupt: fetch again


def _cache_write(num_conv: str, detail: dict) -> None:
    try:
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        tmp = CACHE_DIR / f"{num_conv}.{os.getpid()}.{threading.get_ident()}.tmp"
        tmp.write_text(json.dumps(detail, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, CACHE_DIR / f"{num_conv}.json")  # atomic
    except OSError:
        pass  # the cache is only a speed-up


def get_detail(num_conv: str, offline: bool = False) -> dict:
    """Detail of one call. Cached in memory and on disk (24 h; dates are re-checked in code anyway)."""
    key = ("offline:" if offline else "live:") + str(num_conv)
    if key in _detail_cache:
        return _detail_cache[key]
    if offline:
        detail = _read_sample(f"detail/{num_conv}.json")
    else:
        detail = _cache_read(str(num_conv))
        if detail is None:
            _wait_turn()
            detail = _get("/api/convocatorias", numConv=num_conv)
            if isinstance(detail, dict):
                _cache_write(str(num_conv), detail)
    if not isinstance(detail, dict):
        raise BDNSError(t("BDNS returned an unexpected detail for call {number}.", number=num_conv))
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
    """The main link of a call is ALWAYS its own page on BDNS (by BDNS number), never a field of the call text.
    Why: `urlBasesReguladoras` is often a general ordinance of the body (e.g. 'Ordenanza General de
    Subvenciones'), not this call, and `sedeElectronica` is where applications are filed, not the call.
    Both are offered as clearly labelled extra links (see links_for)."""
    url = bdns_page(detail)
    return (url, "bdns") if url else (None, "none")


def document_url(doc_id) -> str:
    return f"{BASE}/api/convocatorias/documentos?idDocumento={doc_id}"


def pick_document(documents: list[dict], language: str = "es", strict: bool = False) -> dict | None:
    """The call's main PDF (convocatoria / bases), in the chosen language if possible. Annexes and forms score low.
    strict=True returns a document only if its name says it is the call's own text (used for links)."""
    best, best_score = None, -99
    for d in documents or []:
        name = str(d.get("nombreFic") or "")
        if not name.lower().endswith(".pdf") or not d.get("id"):
            continue
        desc = f"{d.get('descripcion') or ''} {name}".lower()
        score = 0
        if re.search(r"convocatoria|convocat\u00f2ria|bases|resoluci", desc):
            score += 2
        if re.search(r"anexo|annex|modelo|model |solicitud|sol\u00b7licitud|formulario|declaraci|justificaci", desc):
            score -= 3
        if language == "ca" and re.search(r"catal|valenci|cooficial", desc):
            score += 1
        elif language != "ca" and re.search(r"espa|castellano|castell", desc):
            score += 1
        elif language != "ca" and "cooficial" in desc:
            score -= 1
        if score > best_score:
            best, best_score = d, score
    if strict and best_score < 2:
        return None
    return best


LINK_LABELS = {
    "en": {"page": "Official BDNS page of this call", "doc": "Call document (PDF, from BDNS)",
           "sede": "Electronic office (where applications are filed): check it is for this call"},
    "es": {"page": "Página oficial de la convocatoria en BDNS", "doc": "Documento de la convocatoria (PDF, BDNS)",
           "sede": "Sede electrónica (presentación de solicitudes): compruebe que corresponde a esta convocatoria"},
    "ca": {"page": "Pàgina oficial de la convocatòria a BDNS", "doc": "Document de la convocatòria (PDF, BDNS)",
           "sede": "Seu electrònica (presentació de sol·licituds): comproveu que correspon a aquesta convocatòria"},
}


def links_for(call: dict, doc_lang: str = "es", label_lang: str = "en") -> list[tuple[str, str]]:
    """[(label, url)]: the BDNS page of the call first; then the call's OWN PDF, only if it is one;
    then the electronic office, if listed. The general regulations link is deliberately not offered."""
    lab = LINK_LABELS.get(label_lang, LINK_LABELS["en"])
    out = []
    if call.get("link"):
        out.append((lab["page"], call["link"]))
    doc = pick_document(call.get("documents") or [], doc_lang, strict=True)
    if doc:
        out.append((f"{lab['doc']}: {doc.get('nombreFic')}", document_url(doc["id"])))
    if call.get("sede_link"):
        out.append((lab["sede"], call["sede_link"]))
    return out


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
    link, _ = best_link(detail)
    organo = detail.get("organo") or {}
    return {
        "bdns_code": detail.get("codigoBDNS"),
        "title": " ".join((detail.get("descripcion") or "").split()),   # one line: titles may contain line breaks
        "body": organo.get("nivel3") or organo.get("nivel2") or organo.get("nivel1") or "",
        "regions": [(r.get("descripcion") or "").strip() for r in detail.get("regiones") or []],
        "budget": detail.get("presupuestoTotal"),
        "start_date": detail.get("fechaInicioSolicitud"),
        "end_date": detail.get("fechaFinSolicitud"),
        # free text describing how the period is counted ("20 días hábiles desde..."): a hint only,
        # never parsed into a date. Untrusted call text: display it, nothing else.
        "text_start": (detail.get("textInicio") or "").strip() or None,
        "text_end": (detail.get("textFin") or "").strip() or None,
        "deadline_status": deadline_status(detail, today),
        "link": link,                                           # always the call's own BDNS page
        "sede_link": clean_url(detail.get("sedeElectronica")),   # electronic office: a labelled extra link
        "documents": [{"id": d.get("id"), "descripcion": d.get("descripcion"), "nombreFic": d.get("nombreFic")}
                      for d in detail.get("documentos") or [] if isinstance(d, dict)],
        "type": detail.get("tipoConvocatoria"),
        "theme": detail.get("descripcionFinalidad"),
        # funding instrument(s) from the detail response (grant, loan, prize ...): shown on the card, no extra call
        "instruments": [" ".join(str(i.get("descripcion") or "").split()) for i in detail.get("instrumentos") or []
                        if isinstance(i, dict) and (i.get("descripcion") or "").strip()],
    }


REMOVAL_REASONS = (mark("cancelled"), mark("not competitive (direct grant)"), mark("not for non-profits"),
                   mark("other region"), mark("no official link"), mark("deadline passed"), mark("detail unavailable"))


def reason_text(reason: str) -> str:
    """A removal reason (English key in the counters) in the app's language."""
    return t(reason)


@dataclass
class SearchResult:
    open_calls: list[dict] = field(default_factory=list)    # deadline in the future
    verify_calls: list[dict] = field(default_factory=list)  # no usable end date: shown separately
    removed: Counter = field(default_factory=Counter)       # reason -> count
    searched: int = 0                                       # candidates returned by the search
    queries: list[str] = field(default_factory=list)        # searches actually run (after expansion)
    generic_used: bool = False                              # the generic NGO searches were added (few results)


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


# Spanish <-> Catalan for common social-sector words. Small on purpose; extend when a test shows a gap.
ES_CA = {
    "discapacidad": "discapacitat", "infancia": "infància", "mujeres": "dones", "mujer": "dona",
    "inclusión": "inclusió", "inclusión social": "inclusió social", "juventud": "joventut",
    "jóvenes": "joves", "mayores": "gent gran", "personas mayores": "persones grans",
    "pobreza": "pobresa", "migrantes": "migrants", "inmigración": "immigració",
    "refugiados": "persones refugiades", "salud mental": "salut mental",
    "violencia machista": "violència masclista", "igualdad": "igualtat", "voluntariado": "voluntariat",
    "medio ambiente": "medi ambient", "cooperación": "cooperació", "educación": "educació",
    "vivienda": "habitatge", "empleo": "ocupació", "drogodependencias": "drogodependències",
    "familias": "famílies", "dependencia": "dependència", "cultura": "cultura", "deporte": "esport",
    "solidaridad": "solidaritat", "diversidad": "diversitat", "exclusión social": "exclusió social",
}
GENERIC_QUERIES = ["entidades sin ánimo de lucro", "entitats sense ànim de lucre", "asociaciones",
                   "tercer sector", "acción social", "IRPF"]


def _norm(text: str) -> str:
    """lower-case, accents removed: 'Infància' and 'infancia' compare equal."""
    return "".join(c for c in unicodedata.normalize("NFD", text.lower()) if unicodedata.category(c) != "Mn")


_TO_CA = {_norm(k): v for k, v in ES_CA.items()}
_TO_ES = {_norm(v): k for k, v in ES_CA.items() if v != k}


GENERIC_MIN_OPEN = 5      # the generic NGO searches are added only when the keywords find fewer open calls than this


def expand_keywords(user_keywords: list[str], generic: bool = True) -> list[str]:
    """User keywords + their Spanish/Catalan counterpart + the generic NGO searches, without duplicates."""
    out: dict[str, str] = {}
    for k in user_keywords:
        for variant in (k, _TO_CA.get(_norm(k)), _TO_ES.get(_norm(k))):
            if variant:
                out.setdefault(variant.lower(), variant)
    if generic and user_keywords:
        for g in GENERIC_QUERIES:
            out.setdefault(g.lower(), g)
    return list(out.values())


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
               region_ids: list[int] | None = None, progress=None,
               finalidad: int | None = None, expand: bool = True) -> SearchResult:
    """Full pipeline: search, detail per candidate, filters.

    keywords: comma-separated text or a list. With expand=True each keyword also searches its
    Spanish/Catalan counterpart, and the generic NGO searches are added. One search per query,
    merged without duplicates.
    No keyword: one search per id in region_ids (region-only browsing); without either, error.
    finalidad: optional theme id (e.g. 5 = social services) applied to every search.
    pages: pages of 50 per search. Details are fetched with at most MAX_WORKERS in parallel; a
    failing detail request is counted as 'detail unavailable' instead of stopping the search.
    progress(done, total) is optional.
    """
    today = today or date.today()
    kws = parse_keywords(keywords)
    if kws:
        queries = expand_keywords(kws, generic=False) if expand else kws
        searches = [dict(keywords=k) for k in queries]
    elif region_ids:
        queries = []
        searches = [dict(keywords="", region_id=r) for r in region_ids]
    else:
        raise BDNSError(t("Enter at least one keyword or choose a region."))

    candidates: dict[str, dict] = {}  # numeroConvocatoria -> search row (merge, no duplicates)
    fetched: dict[str, dict] = {}
    failed = 0

    def run(batch: list[dict]) -> SearchResult:
        """Search, fetch the details not fetched yet, apply the filters to everything found so far."""
        nonlocal failed
        for sp in batch:
            for c in search(sp["keywords"], since, region_id=sp.get("region_id"), pages=pages,
                            offline=offline, finalidad=finalidad):
                candidates.setdefault(str(c["numeroConvocatoria"]), c)
        todo = [n for n in candidates if n not in fetched]
        with ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
            futures = {pool.submit(get_detail, n, offline): n for n in todo}
            for done, fut in enumerate(as_completed(futures), 1):
                try:
                    fetched[futures[fut]] = fut.result()
                except BDNSError:
                    failed += 1
                if progress:
                    progress(done, len(todo))
        details = [fetched[n] for n in candidates if n in fetched]  # keep search order
        res = filter_details(details, today, regions)
        res.searched = len(candidates)
        return res

    result = run(searches)
    if kws and expand and len(result.open_calls) < GENERIC_MIN_OPEN:
        # Few open calls from the keywords alone: now (and only now) add the generic NGO searches.
        extra = [q for q in expand_keywords(kws, generic=True) if q not in queries]
        if extra:
            queries = queries + extra
            result = run([dict(keywords=k) for k in extra])
            result.generic_used = True
    result.queries = queries
    if failed:
        result.removed["detail unavailable"] += failed
    return result
