"""Language switch: English (default) and standard Spanish for everything the app says itself.

How it works: the English text IS the key. `t("Search", ...)` returns the English text unchanged in English and the
entry of `ES` below in Spanish; `{name}` placeholders are filled from keyword arguments. One table (`ES`, in
`i18n_es.py`) holds all Spanish texts. tests/test_i18n.py scans the source for every t("...") call and checks that
the table has it, that placeholders match, and that no entry is unused.

The language is read from the Streamlit session (key "ui_lang") so each visitor has their own; outside Streamlit
(tests, scripts) it is English. NOT translated: call titles and texts from BDNS / the EU portal, the AI's free text
(only asked for in Spanish through the prompt), the draft itself (its own language box), profile contents, log and
CSV column names, server-log details.
"""
from __future__ import annotations

import re

from i18n_es import ES

LANGUAGES = {"en": "English", "es": "Español"}
DEFAULT = "en"
_PLACEHOLDER = re.compile(r"\{(\w+)\}")


def current() -> str:
    """'en' or 'es' for this visitor's session."""
    try:
        from streamlit.runtime import exists
        if exists():
            import streamlit as st
            code = st.session_state.get("ui_lang", DEFAULT)
            return code if code in LANGUAGES else DEFAULT
    except Exception:  # noqa: BLE001 - never break the app because of the language lookup
        pass
    return DEFAULT


def t(text: str, lang: str | None = None, **values) -> str:
    """Translate `text` (the English wording). Missing Spanish entries fall back to English."""
    lang = lang or current()
    out = ES.get(text, text) if lang == "es" else text
    if values:
        out = out.format(**values)
    return out


def placeholders(text: str) -> set[str]:
    return set(_PLACEHOLDER.findall(text))


def mark(text: str) -> str:
    """Marks an English text that is defined at import time and translated later with t(variable)."""
    return text


_MONTHS = {
    "en": ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"),
    "es": ("ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"),
}


def month_abbr(d, lang: str | None = None) -> str:
    return _MONTHS[lang or current()][d.month - 1]


def short_date(d, lang: str | None = None) -> str:
    """'3 Mar 2027' / '3 mar 2027' (no locale needed)."""
    return f"{d.day} {month_abbr(d, lang)} {d.year}"


def month_year(d, lang: str | None = None) -> str:
    return f"{month_abbr(d, lang)} {d.year}"


def num(value, decimals: int = 0, lang: str | None = None) -> str:
    """1234.5 -> '1,234' (English) / '1.234' (Spanish: dot for thousands, comma for decimals)."""
    s = f"{float(value):,.{decimals}f}"
    if (lang or current()) == "es":
        s = s.replace(",", "\0").replace(".", ",").replace("\0", ".")
    return s


def money(value, lang: str | None = None) -> str:
    """'€1,234' (English) / '1.234 €' (Spanish)."""
    lang = lang or current()
    return f"{num(value, 0, lang)} €" if lang == "es" else f"€{num(value, 0, lang)}"
