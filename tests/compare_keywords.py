"""Free, read-only live comparison for the report: open calls found with the profile's focus-area keywords versus
AI-suggested keywords. No AI call here: the suggested words come from a JSON file {"bdns": [...], "eu": [...]}.

  .venv/bin/python -m tests.compare_keywords baseline
  .venv/bin/python -m tests.compare_keywords suggested path/to/suggestion.json
"""
import json
import sys
from datetime import date, timedelta

import profile_store as ps
from sources import bdns, eu_portal

MONTHS, PAGES = 6, 4


def run(bdns_kw: list[str], eu_kw: list[str]) -> dict:
    p = ps.load_profile(ps.EXAMPLE_SLUG)
    regs = {r["name"]: r for r in bdns.load_regions(offline=True)}
    reg = regs[p["region"]]
    res = bdns.find_calls(", ".join(bdns_kw), since=date.today() - timedelta(days=30 * MONTHS),
                          regions=[reg["code"]], region_ids=[1, reg["id"]], pages=PAGES)
    eu = eu_portal.find_calls(", ".join(eu_kw))
    return {"bdns_keywords": bdns_kw, "eu_keywords": eu_kw, "bdns_open": len(res.open_calls),
            "bdns_verify": len(getattr(res, "verify_calls", []) or []), "eu_open": len(eu.open_calls),
            "eu_keyword_matches": sum(1 for c in eu.open_calls if c.get("keyword_match")),
            "bdns_codes": sorted(c["bdns_code"] for c in res.open_calls),
            "eu_ids": sorted(str(c["id"]) for c in eu.open_calls)}


if __name__ == "__main__":
    if sys.argv[1] == "baseline":
        kws = ps.parse_list(ps.load_profile(ps.EXAMPLE_SLUG)["focus_areas"])
        out = run(kws, [])   # before F1 the EU box was not pre-filled: browse only
    else:
        s = json.load(open(sys.argv[2]))
        out = run(s["bdns"], s["eu"])
    print(json.dumps(out, ensure_ascii=False, indent=1))
