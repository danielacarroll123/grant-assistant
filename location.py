"""Batch 3.1: where a Spanish (BDNS) call applies, against the NGO's provinces and municipality. Pure code: no AI, no network.

Rules (all from the call's own region codes and issuing body, nothing guessed):
  * national calls (ES), community-wide calls of the NGO's own community and calls for one of its provinces are kept;
  * a call that names only other provinces / communities goes to "Probably not for you (other province)";
  * a town-council call ("AYUNTAMIENTO DE X") gets the note "Usually only for organisations based in X", and when the
    NGO has typed a municipality that is not X it goes to the same list.
Nothing here removes a call from the data: the other-province calls stay one click away.
"""
from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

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


_PROVINCIAL = re.compile(r"^DIPUTACI[OÓ]N?\s+(?:PROVINCIAL\s+|FORAL\s+|GENERAL\s+)?(?:DE LA |DE LOS |DE LAS |DEL |DE |D')\s*(.+)$",
                         re.IGNORECASE)

# INE province code -> the BDNS (NUTS) code of the province; the islands and the Canary Islands only to community level
_INE_PROVINCE = {
    "01": "ES211", "02": "ES421", "03": "ES521", "04": "ES611", "05": "ES411", "06": "ES431", "07": "ES53", "08": "ES511",
    "09": "ES412", "10": "ES432", "11": "ES612", "12": "ES522", "13": "ES422", "14": "ES613", "15": "ES111", "16": "ES423",
    "17": "ES512", "18": "ES614", "19": "ES424", "20": "ES212", "21": "ES615", "22": "ES241", "23": "ES616", "24": "ES413",
    "25": "ES513", "26": "ES230", "27": "ES112", "28": "ES300", "29": "ES617", "30": "ES620", "31": "ES220", "32": "ES113",
    "33": "ES120", "34": "ES414", "35": "ES70", "36": "ES114", "37": "ES415", "38": "ES70", "39": "ES130", "40": "ES416",
    "41": "ES618", "42": "ES417", "43": "ES514", "44": "ES242", "45": "ES425", "46": "ES523", "47": "ES418", "48": "ES213",
    "49": "ES419", "50": "ES243", "51": "ES630", "52": "ES640",
}
_INE_FILE = Path(__file__).parent / "data" / "ine_municipios.json"
_TOWNS: dict[str, str] | None = None


def _towns() -> dict[str, str]:
    """{normalised municipality name: 'INE province codes, comma separated'} from the INE list kept in the repo (offline)."""
    global _TOWNS
    if _TOWNS is None:
        try:
            _TOWNS = json.loads(_INE_FILE.read_text(encoding="utf-8"))["municipios"]
        except (OSError, ValueError, KeyError):
            _TOWNS = {}
    return _TOWNS


def place_codes(call: dict, regions: list[dict]) -> tuple[str, set[str]]:
    """(place, BDNS codes of the province(s) it can be in) for a council named in the issuing body: a town council
    ("AYUNTAMIENTO DE BURGOS": looked up in the INE list) or a provincial council ("DIPUTACIÓN PROVINCIAL DE TOLEDO").
    Empty codes = not a council or an unknown name. A name that exists in several provinces returns all of them."""
    body = " ".join(str(call.get("body") or "").split())
    m = _PROVINCIAL.match(body)
    if m:
        place = m.group(1).strip()
        want = _norm(place)
        for r in province_options(regions):
            if want in {_norm(part) for part in r["name"].split("/")}:
                return place, {r["code"]}
        return place, set()
    town = municipality_of(call)
    if town:
        pros = _towns().get(_norm(town), "")
        return town, {_INE_PROVINCE[p] for p in pros.split(",") if p in _INE_PROVINCE}
    return "", set()


def _mine(profile: dict, regions: list[dict]) -> str | None:
    r = next((r for r in regions if _norm(r["name"]) == _norm(profile.get("region")) and len(r["code"]) == 4), None)
    return r["code"] if r else None


def _inside(code: str, mine: str | None, selected: set[str]) -> bool:
    if selected:
        return any(code.startswith(s) or s.startswith(code) for s in selected)
    return bool(mine) and code.startswith(mine)


def foreign_body(call: dict, profile: dict, regions: list[dict]) -> str | None:
    """The place named by a council in the issuing body ("DIPUTACIÓN PROVINCIAL DE TOLEDO", "AYUNTAMIENTO DE BURGOS") when
    it lies in another community than the NGO's, else None. A fact from the issuing body checked in code, not from the
    call's region tags (these councils' calls are often tagged just "ES - ESPAÑA"). Needs the NGO's region; a town
    name found in several provinces counts as foreign only when none of them is in the NGO's community."""
    mine = _mine(profile, regions)
    place, codes = place_codes(call, regions)
    if not mine or not codes:
        return None
    return None if any(c.startswith(mine) for c in codes) else place


def foreign_province(call: dict, profile: dict, regions: list[dict]) -> str | None:
    """Like foreign_body, but against the provinces the NGO selected (inside its own community): "AYUNTAMIENTO DE SALOU"
    (Tarragona) when the NGO works in Barcelona. Only when the NGO selected provinces."""
    selected = province_codes(profile.get("provinces"), regions)
    place, codes = place_codes(call, regions)
    if not selected or not codes:
        return None
    return None if any(_inside(c, None, selected) for c in codes) else place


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
    # the issuing council (the region tags of these calls are often just "ES - ESPAÑA")
    if foreign_body(call, profile, regions) or foreign_province(call, profile, regions):
        return Where("other_province", note)
    return Where("ok", note)


def split(calls: list[dict], profile: dict, regions: list[dict]) -> tuple[list[dict], list[tuple[dict, Where]]]:
    """(calls that stay in the main list, [(call, why)] for the collapsed list). Order is kept."""
    main, other = [], []
    for c in calls:
        w = classify(c, profile, regions)
        (main if w.bucket == "ok" else other).append(c if w.bucket == "ok" else (c, w))
    return main, other
