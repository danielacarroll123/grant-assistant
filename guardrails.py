"""Code-side guardrails: what may be shown is decided here, never by the AI.

- A call is shown only with an official link and a deadline that is in the future (checked from the
  raw dates, not from any 'open' flag).
- AI text can never carry a link or a date into the interface: URLs are stripped from it.
- Call texts are untrusted: angle brackets are removed so they cannot close our <call> tags.
"""
from __future__ import annotations

import re
from datetime import date, datetime

from i18n import mark, t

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


def call_links(call: dict, doc_lang: str = "es", label_lang: str = "en") -> list[tuple[str, str]]:
    """[(label, url)] to show for a call: its own BDNS page (or EU portal page) first, extra links labelled."""
    if "bdns_code" in call:
        from sources import bdns
        return bdns.links_for(call, doc_lang, label_lang)
    labels = {"en": "Official call page (EU Funding & Tenders Portal)",
              "es": "Página oficial de la convocatoria (portal de financiación de la UE)",
              "ca": "Pàgina oficial de la convocatòria (portal de finançament de la UE)"}
    return [(labels.get(label_lang, labels["en"]), call["link"])] if call.get("link") else []


SOON_DAYS = 10     # a call closing in fewer days than this is too soon to prepare a good application


def days_left(call: dict, today: date) -> int | None:
    dl = call_deadline(call)
    return None if dl is None else (dl - today).days


def closing_note(call: dict, today: date) -> tuple[str, bool] | None:
    """('closes in 4 days', True) - the bool is True when it closes too soon. None if there is no valid deadline."""
    n = days_left(call, today)
    if n is None or n < 0:
        return None
    when = t("today") if n == 0 else t("tomorrow") if n == 1 else t("in {n} days", n=n)
    if n < SOON_DAYS:
        return t("Closes {when}: probably too soon to prepare a good application.", when=when), True
    return t("Closes {when}.", when=when), False


def has_official_link(call: dict) -> bool:
    link = call.get("link")
    return isinstance(link, str) and link.lower().startswith(("http://", "https://"))


def is_showable(call: dict, today: date) -> tuple[bool, str]:
    """(True, '') or (False, reason). Deadline must be today or later; link must exist."""
    if not has_official_link(call):
        return False, mark("no official link")
    dl = call_deadline(call)
    if dl is None:
        return False, mark("no valid deadline")
    if dl < today:
        return False, mark("deadline passed")
    return True, ""


def untrusted(text, limit: int = 1200) -> str:
    """Text from a call or web page, made safe to place inside our <call> tags."""
    s = re.sub(r"[<>]", " ", str(text or ""))
    s = re.sub(r"\s+", " ", s).strip()
    return s[:limit]


def strip_urls(text, limit: int = 600) -> str:
    """AI text for display: links removed (the only links shown come from code)."""
    s = _URL.sub("[link removed]", str(text or ""))
    s = re.sub(r"[ \t]+", " ", s)                    # keep line breaks: drafts use paragraphs and "- " bullets
    s = re.sub(r"[ \t]*\n[ \t]*", "\n", s)
    return re.sub(r"\n{3,}", "\n\n", s).strip()[:limit]


# ---------------------------------------------------------------------- [VERIFY] marking (Step D)
# Done in code after the AI answers, so it still works when the model ignores the prompt.
import unicodedata

VERIFY = "[VERIFY]"

_MONTHS = ("enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|setiembre|octubre|noviembre|diciembre|"
           "gener|febrer|març|maig|juny|juliol|setembre|novembre|desembre|"
           "january|february|march|april|may|june|july|august|september|october|november|december")
_WORDS = {  # number words (es / ca / en). Ambiguous words (un, una, one, set, nou, deu) are left out on purpose.
    "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6, "siete": 7, "ocho": 8, "nueve": 9, "diez": 10,
    "once": 11, "doce": 12, "trece": 13, "catorce": 14, "quince": 15, "veinte": 20, "treinta": 30, "cuarenta": 40,
    "cincuenta": 50, "sesenta": 60, "cien": 100, "ciento": 100, "mil": 1000,
    "quatre": 4, "cinc": 5, "sis": 6, "vuit": 8, "onze": 11, "dotze": 12, "tretze": 13, "catorze": 14,
    "quinze": 15, "vint": 20, "trenta": 30, "quaranta": 40, "cinquanta": 50, "seixanta": 60, "cent": 100,
    "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "eleven": 11, "twelve": 12, "fifteen": 15, "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50,
    "sixty": 60, "hundred": 100, "thousand": 1000, "million": 1_000_000, "millón": 1_000_000, "milió": 1_000_000,
}
_POSITION = (r"(?:months?|mes(?:es)?|mesos|quarters?|trimestres?|phases?|fases?|years?|años?|anys?|stages?|etapas?|"
             r"weeks?|semanas?|setmanes?|steps?|pasos?)")
_TOKEN = re.compile(
    r"(?P<pos>\b" + _POSITION + r"\s*\d{1,2}(?:\s*(?:-|–|a|al|to|and|y|i)\s*\d{1,2})?\b|\b[QT][1-4]\b)"
    r"|(?P<date>\b\d{1,2}[/.\-]\d{1,2}[/.\-]\d{2,4}\b"
    r"|\b\d{1,2}(?:\s+de)?\s+(?:" + _MONTHS + r")(?:\s+(?:de|del)?\s*\d{4})?\b)"
    r"|(?P<num>(?:€|EUR)\s?\d[\d.,]*|\d[\d.,]*(?:\s?(?:%|€|EUR|euros?))?)"
    r"|(?P<word>\b(?:" + "|".join(sorted(_WORDS, key=len, reverse=True)) + r")\b)",
    re.IGNORECASE)
_AFTER_MARK = re.compile(r"\s*\[VERIFY", re.IGNORECASE)


def _plain(text: str) -> str:
    s = unicodedata.normalize("NFD", str(text or "").lower())
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


def _value(tok: str) -> float | None:
    """'90.000 €' / '90,000' / '12,5%' / 'dos' -> number; None if it is not a plain number."""
    t = tok.lower().replace("€", "").replace("eur", "").replace("euros", "").replace("euro", "").replace("%", "").strip()
    if t in _WORDS:
        return float(_WORDS[t])
    if re.fullmatch(r"\d{1,3}(?:[.,]\d{3})+", t):
        return float(re.sub(r"[.,]", "", t))
    t = t.rstrip(".,").replace(",", ".")
    try:
        return float(t)
    except ValueError:
        return None


def _line_number_prefix(text: str, start: int) -> bool:
    """A list marker like '1.' or '2)' at the start of a line is numbering, not a figure."""
    line_start = text.rfind("\n", 0, start) + 1
    return re.fullmatch(r"\s*\d{1,2}[.)]?\s*", text[line_start:start + len(text[start:start + 3].rstrip('. )'))]) is not None \
        and re.match(r"\s*\d{1,2}[.)]\s", text[line_start:]) is not None


def allowed_values(profile: dict) -> tuple[set[float], str]:
    """Numbers the profile itself contains (numeric fields + digits/number words in its texts), and its text."""
    texts = " ".join(str(profile.get(k) or "") for k in
                     ("mission", "region", "beneficiaries", "project_idea")) + " " + " ".join(profile.get("focus_areas") or [])
    vals = {float(profile.get(k) or 0) for k in ("staff", "volunteers", "annual_budget")}
    for m in _TOKEN.finditer(texts):
        if m.group("num") or m.group("word"):
            v = _value(m.group("num") or m.group("word"))
            if v is not None:
                vals.add(v)
    return vals, texts


def mark_verify(text: str, profile: dict) -> tuple[str, int]:
    """Append [VERIFY] after every number, date, amount, percentage or count that is not in the profile.
    Simple positions ('Month 3', 'Q2', 'Phase 1', 'Year 1') and list numbering are exempt. Idempotent."""
    vals, ptext = allowed_values(profile)
    ptext_plain = _plain(ptext)
    out, last, n = [], 0, 0
    for m in _TOKEN.finditer(text):
        if m.group("pos"):
            continue
        tok = m.group(0).rstrip(".,")
        end = m.start() + len(tok)
        if _AFTER_MARK.match(text, end):
            continue
        if _line_number_prefix(text, m.start()) and m.group("num"):
            continue
        if m.group("date"):
            ok = _plain(tok) in ptext_plain
        else:
            v = _value(tok)
            ok = v is not None and v in vals
        if not ok:
            out.append(text[last:end] + " " + VERIFY)
            last, n = end, n + 1
    out.append(text[last:])
    return "".join(out), n


def count_unmarked(text: str, profile: dict) -> int:
    """Figures in (possibly user-edited) text that are neither in the profile nor marked. Never edits the text."""
    return mark_verify(text, profile)[1]


_NAME = re.compile(r"(?<![\w'’-])([A-ZÁÉÍÓÚÀÈÒÏÜÇÑ][\wáéíóúàèòïüçñ'’·-]+"
                   r"(?:\s+(?:(?:de|del|la|las|los|el|i|d'|of|the|and|y|for)\s+)?[A-ZÁÉÍÓÚÀÈÒÏÜÇÑ][\wáéíóúàèòïüçñ'’·-]+)*)")
_COMMON = set(_MONTHS.split("|")) | {"lunes", "martes", "miercoles", "jueves", "viernes", "sabado", "domingo",
          "monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday", "verify", "espana", "spain",
          "europa", "europe", "catalunya", "cataluna", "union", "european", "europea", "europeu", "ue", "eu",
          "mes", "meses", "mesos", "fase", "fases", "trimestre", "trimestres", "any", "anys", "ano", "anos", "month",
          "months", "phase", "phases", "quarter", "year", "years", "etapa", "stage", "semana", "setmana", "week"}


def unknown_names(text: str, known_text: str, limit: int = 12) -> list[str]:
    """Capitalised names in the draft that appear in neither the profile nor the call. Best-effort: a
    safety net that lists names for the user to check, not a guarantee. A lone capitalised word at the
    start of a sentence or bullet is ignored (normal capitalisation)."""
    known = set(re.findall(r"\w+", _plain(known_text)))
    found: list[str] = []
    for m in _NAME.finditer(text):
        name = m.group(1)
        before = text[:m.start()].rstrip(" \t")
        sentence_start = (not before) or before[-1] in ".!?:\n-*•#>" or before.endswith(VERIFY)
        words = re.findall(r"\w+", _plain(name))
        if len(name.split()) == 1 and sentence_start:
            continue
        if all(w in known or w in _COMMON or len(w) < 3 for w in words):
            continue
        if name not in found:
            found.append(name)
    return found[:limit]


# ---------------------------------------------------------------------- language check (Step D)
_LANG_WORDS = {  # words that clearly belong to one language (ambiguous ones such as el/la/que/del are left out)
    "es": {"los", "las", "y", "con", "para", "por", "una", "está", "están", "son", "sus", "como", "más", "también"},
    "ca": {"els", "les", "i", "amb", "és", "són", "per", "dels", "també", "aquest", "aquesta", "seu", "seva", "més", "als"},
    "en": {"the", "and", "with", "for", "of", "is", "are", "to", "their", "that", "this", "will"},
}


def guess_language(text: str) -> str | None:
    """'es' / 'ca' / 'en' by distinctive words, or None if the text is too short or unclear. A safety net only."""
    words = re.findall(r"[a-zàèéíòóúïüç·]+", str(text or "").lower())
    score = {k: sum(w in ws for w in words) for k, ws in _LANG_WORDS.items()}
    best = max(score, key=score.get)
    others = sorted(score.values())[-2]
    return best if score[best] >= 6 and score[best] >= 2 * max(others, 1) else None
