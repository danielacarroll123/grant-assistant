"""Rules text for ONE chosen grant (Step D). Everything returned here is untrusted data.

BDNS: the call's own fields + the main call document (PDF), read with pypdf if it is installed.
EU:   the conditions the portal's search publishes (eligibility/admissibility) + title, topics, type of action.
Nothing is invented: if a text cannot be read, `notes` says so and the draft is written from the short fields.
"""
from __future__ import annotations

import html
import io
import json
import logging
import re
import time
from dataclasses import dataclass, field
from pathlib import Path

import requests

from i18n import t
from sources import bdns, eu_portal
from sources.bdns import pick_document  # noqa: F401  (kept importable from here)

MAX_CHARS = 40_000            # about 13K tokens: well inside the 50K-token input guard
MAX_PDF_BYTES = 15 * 1024 * 1024
DOWNLOAD_TIMEOUT = 30
CACHE_DIR = Path(__file__).resolve().parent.parent / "data" / "cache" / "rules"  # git-ignored
CACHE_TTL_SECONDS = 24 * 3600


@dataclass
class RulesText:
    text: str = ""                  # untrusted: call fields and rules, to be wrapped and cleaned before use
    read_rules: bool = False        # True only if the rules document / conditions text was really read
    truncated: bool = False
    notes: list[str] = field(default_factory=list)       # for the user: what was and was not read
    documents: list[str] = field(default_factory=list)   # names of documents listed for the call (BDNS)
    doc_name: str | None = None


def _html_to_text(raw: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", raw or ""))).strip()


def _cache_read(key: str) -> dict | None:
    try:
        p = CACHE_DIR / f"{key}.json"
        if time.time() - p.stat().st_mtime > CACHE_TTL_SECONDS:
            return None
        d = json.loads(p.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) and isinstance(d.get("text"), str) else None
    except (OSError, ValueError):
        return None


def _cache_write(key: str, data: dict) -> None:
    try:
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        tmp = CACHE_DIR / f"{key}.json.tmp"
        tmp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        tmp.replace(CACHE_DIR / f"{key}.json")
    except OSError:
        pass


def extract_pdf_text(data: bytes, cap: int = MAX_CHARS, max_pages: int | None = None) -> tuple[str, bool]:
    """(text, truncated). Needs pypdf (lazy import). Raises ImportError / ValueError for the caller to explain.
    truncated is True when the character cap or the page cap cut the document."""
    from pypdf import PdfReader   # optional dependency
    logging.getLogger("pypdf").setLevel(logging.ERROR)
    try:
        reader = PdfReader(io.BytesIO(data))
        parts, total, truncated = [], 0, False
        for number, page in enumerate(reader.pages):
            if max_pages is not None and number >= max_pages:
                truncated = True
                break
            t = page.extract_text() or ""
            if total + len(t) > cap:
                parts.append(t[: cap - total])
                truncated = True
                break
            parts.append(t)
            total += len(t)
    except ImportError:
        raise
    except Exception as e:  # noqa: BLE001 - damaged or encrypted PDF
        raise ValueError("the PDF could not be read") from e
    return "\n".join(parts), truncated


def _download(doc_id) -> bytes:
    try:
        with requests.get(bdns.BASE + "/api/convocatorias/documentos", params={"idDocumento": doc_id},
                          headers=bdns.HEADERS, timeout=DOWNLOAD_TIMEOUT, stream=True) as r:
            r.raise_for_status()
            buf = bytearray()
            for chunk in r.iter_content(65536):
                buf += chunk
                if len(buf) > MAX_PDF_BYTES:
                    raise ValueError("the document is too large")
            return bytes(buf)
    except requests.RequestException as e:
        raise ValueError("the document could not be downloaded") from e


def _bdns_fields_text(detail: dict) -> str:
    organo = detail.get("organo") or {}
    bits = [("Title", detail.get("descripcion")), ("Issuing body", organo.get("nivel3") or organo.get("nivel2")),
            ("Regulatory bases", detail.get("descripcionBasesReguladoras")),
            ("Beneficiary types", ", ".join(b.get("descripcion", "") for b in detail.get("tiposBeneficiarios") or [])),
            ("Instruments", ", ".join(b.get("descripcion", "") for b in detail.get("instrumentos") or [])),
            ("Objectives", ", ".join(str(o) if isinstance(o, str) else str(o.get("descripcion", ""))
                                     for o in detail.get("objetivos") or [])),
            ("Total budget (EUR)", detail.get("presupuestoTotal")), ("Application period text", detail.get("textFin"))]
    return "\n".join(f"{k}: {v}" for k, v in bits if v not in (None, "", []))


def get_bdns_rules(call: dict, language: str = "es", offline: bool = False, max_chars: int = MAX_CHARS) -> RulesText:
    out = RulesText()
    try:
        detail = bdns.get_detail(str(call.get("bdns_code")), offline=offline)
    except bdns.BDNSError as e:
        out.notes.append(t("The call details could not be loaded again ({error}). The draft uses the short call data only.", error=e))
        return out
    out.text = _bdns_fields_text(detail)
    docs = detail.get("documentos") or []
    out.documents = [str(d.get("descripcion") or d.get("nombreFic")) for d in docs if d.get("descripcion") or d.get("nombreFic")]
    doc = pick_document(docs, language)
    if doc is None:
        out.notes.append(t("The call lists no PDF document, so the rules were not read: check them yourself."))
        return out
    out.doc_name = doc.get("nombreFic")
    if offline:
        out.notes.append(t("Offline mode: the rules document was not downloaded. Check the rules yourself."))
        return out
    key = f"bdns_{doc['id']}" + ("" if max_chars == MAX_CHARS else f"_{max_chars}")   # the draft's 40,000-character text keeps its own cache
    cached = _cache_read(key)
    try:
        if cached:
            text, truncated = cached["text"], bool(cached.get("truncated"))
        else:
            text, truncated = extract_pdf_text(_download(doc["id"]), cap=max_chars)
            _cache_write(key, {"text": text, "truncated": truncated})
    except ImportError:
        out.notes.append(t("The PDF reader (pypdf) is not installed, so the rules were not read: "
                           "run `pip install -r requirements.txt` or check the rules yourself."))
        return out
    except ValueError as e:
        out.notes.append(t("The rules document could not be read ({error}). Check the rules yourself.", error=e))
        return out
    if len(text.strip()) < 200:
        out.notes.append(t("The rules PDF has no readable text (probably a scan). Check the rules yourself."))
        return out
    out.text += f"\n\nRules document ({out.doc_name}):\n{text}"
    out.read_rules, out.truncated = True, truncated
    if truncated:
        out.notes.append(t("Only the first {n} characters of the rules were read. Read the rest yourself.", n=f"{max_chars:,}"))
    return out


def get_eu_rules(call: dict, offline: bool = False) -> RulesText:
    out = RulesText()
    base = [("Topic", call.get("title")), ("Call", call.get("call_title")), ("Programme", call.get("programme")),
            ("Type of action", call.get("type_of_action")), ("Topics", ", ".join(call.get("topics") or [])),
            ("Min grant (EUR)", call.get("min_grant")), ("Max grant (EUR)", call.get("max_grant"))]
    out.text = "\n".join(f"{k}: {v}" for k, v in base if v not in (None, "", []))
    if offline:
        out.notes.append(t("Offline mode: the EU conditions were not loaded. Check the call yourself."))
        return out
    try:
        results = eu_portal._post(str(call.get("id")), 1, 5)["results"]
        match = next((r for r in results if eu_portal.first(r.get("metadata") or {}, "identifier") == call.get("id")), None)
    except eu_portal.EUPortalError as e:
        out.notes.append(t("The EU conditions could not be loaded ({error}). The draft uses the short call data only.", error=e))
        return out
    cond = _html_to_text(eu_portal.first((match or {}).get("metadata") or {}, "topicConditions") or "")
    if len(cond) < 50:
        out.notes.append(t("The EU portal published no conditions text for this topic. Read the call document yourself."))
        return out
    out.text += "\n\nConditions published by the portal:\n" + cond[:MAX_CHARS]
    out.read_rules = True
    out.notes.append(t("Only the conditions published in the portal were read, not the full call document: "
                       "read the call document for objectives, expected outcomes and award criteria."))
    return out


def get_rules(item: dict, language: str = "es", offline: bool = False, max_chars: int = MAX_CHARS) -> RulesText:
    """max_chars: how much of the rules document is read. The draft uses the default (40,000); the eligibility check
    reads the whole document (it then picks the relevant sections itself, see eligibility.select_sections)."""
    if item["source"] == "BDNS":
        return get_bdns_rules(item["call"], language, offline, max_chars)
    return get_eu_rules(item["call"], offline)
