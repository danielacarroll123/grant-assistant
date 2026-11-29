"""Batch 3.1: where a Spanish (BDNS) call applies, against the NGO's provinces and municipality. Pure code: no AI, no network.

Rules (all from the call's own region codes and issuing body, nothing guessed):
  * national calls (ES), community-wide calls of the NGO's own community and calls for one of its provinces are kept;
  * a call that names only other provinces / communities goes to "Probably not for you (other province)";
  * a town-council call ("AYUNTAMIENTO DE X") gets the note "Usually only for organisations based in X", and when the
    NGO has typed a municipality that is not X it goes to the same list.
Nothing here removes a call from the data: the other-province calls stay one click away.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

NATIONAL = "ES"
_PROVINCE_CODE = re.compile(r"^ES\d{3}$")          # NUTS3: provinces and, for the islands, island councils
_MUNICIPAL = re.compile(r"^(?:AYUNTAMIENTO|AJUNTAMENT|CONCELLO|UDALA)\s+(?:DE LA |DE LOS |DE LAS |DE LES |DEL |DE |D')\s*(.+)$",
                        re.IGNORECASE)


def _norm(text) -> str:
    s = unicodedata.normalize("NFD", str(text or "").lower())
    return " ".join("".join(c for c in s if unicodedata.category(c) != "Mn").split())


def province_options(regions: list[dict]) -> list[dict]:
    """The Spanish provinces from the BDNS region list ({id, code, name}), sorted by name."""
    return sorted((r for r in regions if _PROVINCE_CODE.match(r.get("code", ""))), key=lambda r: _norm(r["name"]))


def province_codes(names, regions: list[dict]) -> set[str]:
    wanted = {_norm(n) for n in names or [] if str(n).strip()}
    return {r["code"] for r in province_options(regions) if _norm(r["name"]) in wanted}


def call_codes(call: dict) -> list[str]:
    return [(r or "").split(" - ")[0].strip().upper() for r in call.get("regions") or []]


def municipality_of(call: dict) -> str | None:
    """'AYUNTAMIENTO DE MOIÀ' -> 'MOIÀ' (from the issuing body), or None when the body is not a town council."""
    m = _MUNICIPAL.match(" ".join(str(call.get("body") or "").split()))
    return m.group(1).strip() if m else None


_PROVINCIAL = re.compile(r"^(?:DIPUTACI[OÓ]N?|DIPUTACI[OÓ]) (?:PROVINCIAL |FORAL |GENERAL )?(?:DE LA |DE LOS |DE LAS |DEL |DE |D')\s*(.+)$",
                         re.IGNORECASE)


def foreign_body(call: dict, profile: dict, regions: list[dict]) -> str | None:
    """The province named by a provincial council ("DIPUTACIÓN PROVINCIAL DE TOLEDO") when it lies in another community
    than the NGO's, else None. A fact from the issuing body, checked in code; it needs the NGO's region, and the
    call's own region tags are not trusted (a Toledo council call can be tagged just "ES - ESPAÑA")."""
    m = _PROVINCIAL.match(" ".join(str(call.get("body") or "").split()))
    mine = next((r for r in regions if _norm(r["name"]) == _norm(profile.get("region")) and len(r["code"]) == 4), None)
    if not m or not mine:
        return None
    prov = next((r for r in province_options(regions) if _norm(r["name"]) == _norm(m.group(1))), None)
    if not prov or prov["code"].startswith(mine["code"]):
        return None
    if prov["code"] in province_codes(profile.get("provinces"), regions):
        return None
    return prov["name"]


@dataclass
class Where:
    bucket: str            # "ok" | "other_province" | "other_municipality"
    note: str = ""         # shown under the card ("" = nothing to say)


def classify(call: dict, profile: dict, regions: list[dict]) -> Where:
    from i18n import t
    town = municipality_of(call)
    note = t("Usually only for organisations based in {town}.", town=town.title()) if town else ""
    mine = _norm(profile.get("municipality"))
    if town and mine and _norm(town) != mine:
        return Where("other_municipality", note)
    selected = province_codes(profile.get("provinces"), regions)
    codes = [c for c in call_codes(call) if c]
    if selected and codes and not any(c == NATIONAL or c in selected or any(s.startswith(c) for s in selected) for c in codes):
        return Where("other_province", note)
    return Where("ok", note)


def split(calls: list[dict], profile: dict, regions: list[dict]) -> tuple[list[dict], list[tuple[dict, Where]]]:
    """(calls that stay in the main list, [(call, why)] for the collapsed list). Order is kept."""
    main, other = [], []
    for c in calls:
        w = classify(c, profile, regions)
        (main if w.bucket == "ok" else other).append(c if w.bucket == "ok" else (c, w))
    return main, other
