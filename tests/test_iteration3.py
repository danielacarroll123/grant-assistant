"""Iteration 3 (relevance): location, less noise, split ranking output, low relevance, no-match banner, integrity flag."""
import json
from datetime import date

import pytest
from streamlit.testing.v1 import AppTest

import location
import profile_store as ps
from sources import bdns
from tests.test_app_rank import APP, env, rank_button, start  # noqa: F401
from tests.test_ranking import bdns as make_call

REGIONS = bdns.load_regions(offline=True)
TODAY = date(2026, 11, 26)


def texts(group):
    return " ".join(e.value for e in group)


# ---- 3.1 location ------------------------------------------------------------------------------------------

def call(regions, body="Diputación X", **kw):
    return make_call(1, regions=regions, body=body, **kw)


def where(c, **profile):
    return location.classify(c, profile, REGIONS)


def test_province_list_has_all_spanish_provinces():
    names = [r["name"] for r in location.province_options(REGIONS)]
    for n in ("Barcelona", "Girona", "Madrid", "Sevilla", "Ceuta", "Melilla", "Araba/Álava", "Gipuzkoa", "Tenerife"):
        assert n in names
    assert len(names) >= 50 and names == sorted(names, key=location._norm)


def test_other_province_calls_move_out_but_national_community_and_own_province_stay():
    mine = {"provinces": ["Barcelona"]}
    assert where(call(["ES511 - Barcelona"]), **mine).bucket == "ok"
    assert where(call(["ES - ESPAÑA "]), **mine).bucket == "ok"
    assert where(call(["ES51 - CATALUÑA"]), **mine).bucket == "ok"                         # community-wide
    assert where(call(["ES512 - Girona"]), **mine).bucket == "other_province"
    assert where(call(["ES512 - Girona", "ES511 - Barcelona"]), **mine).bucket == "ok"     # one of several is mine
    assert where(call(["ES523 - Valencia / València"]), **mine).bucket == "other_province"  # another community
    assert where(call(["ES512 - Girona"])).bucket == "ok"                                    # no province chosen: nothing moves


def test_town_council_note_and_municipality_rule():
    c = call(["ES512 - Girona"], body="AYUNTAMIENTO DE MOIÀ")
    assert location.municipality_of(c) == "MOIÀ"
    assert location.municipality_of(call(["ES"], body="Diputació de Barcelona")) is None
    assert location.municipality_of(call(["ES"], body="AJUNTAMENT D'OLOT")) == "OLOT"
    w = where(c)                                         # no municipality typed: the note is shown, the call stays
    assert w.bucket == "ok" and w.note == "Usually only for organisations based in Moià."
    assert where(c, municipality="Moià").bucket == "ok"
    assert where(c, municipality="moia").bucket == "ok"                                      # accents and case do not matter
    other = where(c, municipality="Sabadell")
    assert other.bucket == "other_municipality" and "Moià" in other.note


def test_split_keeps_order_and_returns_the_reason():
    a, b, c = call(["ES511 - Barcelona"]), call(["ES512 - Girona"]), call(["ES"])
    main, other = location.split([a, b, c], {"provinces": ["Barcelona"]}, REGIONS)
    assert main == [a, c] and [x[0] for x in other] == [b] and other[0][1].bucket == "other_province"


def test_profile_keeps_provinces_and_municipality_and_old_profiles_load():
    p = ps.normalise({"provinces": ["Barcelona", " girona ", "Barcelona"], "municipality": "  Moià  "})
    assert p["provinces"] == ["Barcelona", "girona"] and p["municipality"] == "Moià"
    assert ps.loads(ps.dumps(p))["provinces"] == p["provinces"]
    old = ps.normalise({"mission": "x"})
    assert old["provinces"] == [] and old["municipality"] == ""


def search_app(env, calls, provinces=("Barcelona",), municipality=""):
    at = start(n_calls=0)
    at.session_state["p_provinces"] = list(provinces)
    at.session_state["p_municipality"] = municipality
    at.session_state["result"] = (bdns.SearchResult(open_calls=calls, searched=len(calls)), ["x"], ["CATALUÑA"])
    return at.run()


def test_app_search_moves_other_province_calls_to_a_collapsed_list_and_rank_ignores_them(env):
    a = make_call(1, type="Concurrencia competitiva", regions=["ES511 - Barcelona"], text_start=None, text_end=None)
    b = make_call(2, type="Concurrencia competitiva", regions=["ES512 - Girona"], text_start=None, text_end=None)
    at = search_app(env, [a, b])
    assert not at.exception
    ex = [e for e in at.tabs[2].expander if e.label.startswith("Probably not for you (other province)")]
    assert len(ex) == 1 and ex[0].label.endswith("(1)")
    assert "Ayudas a entidades de discapacidad 2" in texts(ex[0].markdown)
    main_md = texts(at.tabs[2].markdown)
    assert "Ayudas a entidades de discapacidad 1" in main_md
    rank_button(at).click().run()                                    # only the main call is sent to the AI
    sent = env.requests[0]["messages"][0]["content"]
    assert "discapacidad 1" in sent and "discapacidad 2" not in sent


def test_app_shows_the_town_council_note_on_the_card(env):
    c = make_call(3, type="Concurrencia competitiva", body="AYUNTAMIENTO DE MOIÀ", regions=["ES512 - Girona"], text_start=None, text_end=None)
    at = search_app(env, [c], provinces=())
    assert any("Usually only for organisations based in Moià." in x.value for x in at.tabs[2].caption)
    at = search_app(env, [c], provinces=(), municipality="Sabadell")
    assert any(e.label.startswith("Probably not for you") for e in at.tabs[2].expander)


def test_profile_form_has_province_and_municipality_and_saves_them(env, tmp_path, monkeypatch):
    monkeypatch.setattr(ps, "PROFILE_DIR", tmp_path / "profiles")
    at = AppTest.from_file(APP, default_timeout=60).run()
    ms = next(m for m in at.tabs[0].multiselect if m.key == "p_provinces")
    assert "Barcelona" in ms.options and len(ms.options) >= 50
    at.multiselect(key="p_provinces").set_value(["Barcelona", "Girona"])
    at.text_input(key="p_municipality").set_value("Moià")
    at.text_input(key="p_name").set_value("Loc NGO")
    at.text_input(key="save_name").set_value("loc").run()
    next(b for b in at.button if b.label == "Save profile").click().run()
    saved = json.loads((tmp_path / "profiles" / "loc.json").read_text(encoding="utf-8"))
    assert saved["provinces"] == ["Barcelona", "Girona"] and saved["municipality"] == "Moià"


# ---- 3.2 less noise ------------------------------------------------------------------------------------------

from tests.test_bdns import fake_search  # noqa: E402


def rows_for(queries, n_first, n_other=0):
    rows = {}
    for i, k in enumerate(queries):
        rows[(k, None)] = [{"numeroConvocatoria": 100 + j} for j in range(n_first if i == 0 else n_other)]
    return rows


def test_generic_searches_are_skipped_when_the_keywords_find_enough_open_calls(monkeypatch):
    kw_queries = bdns.expand_keywords(["discapacidad"], generic=False)
    rows = rows_for(kw_queries + list(bdns.GENERIC_QUERIES), n_first=bdns.GENERIC_MIN_OPEN)
    calls = fake_search(monkeypatch, rows)
    r = bdns.find_calls("discapacidad", since=date(2026, 5, 12), today=date(2026, 11, 12))
    assert len(r.open_calls) >= bdns.GENERIC_MIN_OPEN and not r.generic_used
    assert not any(c[0] in bdns.GENERIC_QUERIES for c in calls) and set(r.queries) == {c[0] for c in calls}


def test_generic_searches_are_added_when_there_are_few_open_calls(monkeypatch):
    kw_queries = bdns.expand_keywords(["discapacidad"], generic=False)
    rows = rows_for(kw_queries + list(bdns.GENERIC_QUERIES), n_first=2)
    rows[(bdns.GENERIC_QUERIES[0], None)] = [{"numeroConvocatoria": 500 + j} for j in range(6)]
    calls = fake_search(monkeypatch, rows)
    r = bdns.find_calls("discapacidad", since=date(2026, 5, 12), today=date(2026, 11, 12))
    assert r.generic_used and all(g in r.queries for g in bdns.GENERIC_QUERIES)
    assert len(r.open_calls) == 8 and r.searched == 8             # the first two plus the six new ones, no duplicates
    first_generic = next(i for i, c in enumerate(calls) if c[0] in bdns.GENERIC_QUERIES)
    assert all(c[0] not in bdns.GENERIC_QUERIES for c in calls[:first_generic])      # the keyword searches ran first


def test_app_says_when_generic_terms_were_added(env):
    at = start(n_calls=0)
    at.session_state["result"] = (bdns.SearchResult(open_calls=[], searched=0, generic_used=True), ["x"], [])
    at.run()
    assert any("fewer than 5 open calls" in c.value for c in at.tabs[2].caption)


def eu_call(n, match, deadline="2027-03-01"):
    from tests.test_ranking import eu
    c = eu(n, deadline=deadline)
    c["keyword_match"] = match
    return c


def test_eu_calls_without_a_keyword_match_are_capped_at_three(env):
    import ranking
    eus = [eu_call(i, True) for i in range(1, 4)] + [eu_call(i, False, deadline=f"2027-0{i - 2}-15") for i in range(4, 10)]
    sel = ranking.select_candidates([], eus, {}, TODAY)
    ids = [it["call"]["id"] for it in sel.items]
    assert len(ids) == 6 and all(f"CERV-2027-{i}" in ids for i in (1, 2, 3))
    assert ids.count("CERV-2027-4") + ids.count("CERV-2027-5") + ids.count("CERV-2027-6") == 3     # the three nearest deadlines
    assert sel.dropped["EU call without a keyword match"] == 3


def test_eu_calls_are_all_kept_when_the_search_had_no_keywords():
    import ranking
    eus = [eu_call(i, None) for i in range(1, 9)]
    assert len(ranking.select_candidates([], eus, {}, TODAY).items) == 8


# ---- 3.3 ranking output split: relevance, eligibility + blocking requirement, next step ----------------------------

import ranking as rk  # noqa: E402

IDS = {"c1", "c2", "c3"}


def vrows(rows):
    return rk.validate(json.dumps({"rankings": rows}), IDS)[0]


def test_relevance_is_taken_from_the_answer_or_derived_from_the_score():
    out = vrows([{"id": "c1", "relevance": "HIGH", "fit_score": 10}, {"id": "c2", "fit_score": 70},
                 {"id": "c3", "relevance": "great", "fit_score": 45}])
    assert (out["c1"]["relevance"], out["c2"]["relevance"], out["c3"]["relevance"]) == ("high", "high", "medium")
    assert vrows([{"id": "c1", "fit_score": 39}])["c1"]["relevance"] == "low"
    assert rk.derive_relevance(65) == "high" and rk.derive_relevance(64) == "medium" and rk.derive_relevance(40) == "medium"


def test_a_blocked_call_is_never_a_strong_match():
    out = vrows([{"id": "c1", "relevance": "high", "fit_score": 95, "eligibility": "not_eligible",
                  "blocking_requirement": "Only for federations."},
                 {"id": "c2", "relevance": "high", "fit_score": 90, "eligibility": "eligible",
                  "blocking_requirement": "Needs 3 years of activity."},
                 {"id": "c3", "relevance": "high", "fit_score": 80, "eligibility": "eligible"}])
    assert out["c1"]["relevance"] == "medium" and out["c2"]["relevance"] == "medium" and out["c3"]["relevance"] == "high"
    assert out["c1"]["fit_score"] == 95                                     # the number is kept (Developer view)
    assert rk.blocked(out["c1"]) and rk.blocked(out["c2"]) and not rk.blocked(out["c3"])
    assert not rk.is_strong(out["c1"]) and not rk.is_strong(out["c2"]) and rk.is_strong(out["c3"])


def test_blocking_requirement_and_next_step_have_links_stripped_and_are_short():
    out = vrows([{"id": "c1", "fit_score": 50, "blocking_requirement": "see https://x.y/z " + "a" * 400,
                  "next_step": "go to www.evil.org now"}])
    assert "http" not in out["c1"]["blocking_requirement"] and len(out["c1"]["blocking_requirement"]) <= 200
    assert "evil" not in out["c1"]["next_step"]


def test_merge_orders_by_blocked_then_relevance_then_score():
    items = [{"id": f"c{i}", "key": f"k{i}", "call": {}, "source": "BDNS", "view": {}} for i in (1, 2, 3, 4)]
    ai = {"c1": dict(relevance="medium", fit_score=60, eligibility="eligible", blocking_requirement=""),
          "c2": dict(relevance="high", fit_score=70, eligibility="eligible", blocking_requirement=""),
          "c3": dict(relevance="medium", fit_score=90, eligibility="not_eligible", blocking_requirement="x"),
          "c4": dict(relevance="high", fit_score=80, eligibility="eligible", blocking_requirement="")}
    for a in ai.values():
        a.update(grant_size_vs_budget="unknown", size_note="")
    ranked, _ = rk.merge(items, ai)
    assert [r["item"]["id"] for r in ranked] == ["c4", "c2", "c1", "c3"]


def test_prompt_asks_for_the_split_fields_and_the_version_changed():
    p = rk.SYSTEM_PROMPT
    for needle in ('"relevance"', "THEMATIC relevance only", "blocking_requirement", "next_step", "Do NOT lower it because of eligibility"):
        assert needle in p
    assert rk.PROMPT_VERSION >= 3


def ranked_app(env, score=None, integrity=None, **over):
    from tests.fakes import ids_in_request, make_response, ranking_json

    def reply(req):
        data = json.loads(ranking_json(ids_in_request(req), **({"score": score} if score else {}), **over))
        if integrity is not None:
            data = {"integrity": integrity, **data}
        return make_response(json.dumps(data))
    env._reply = reply
    at = start()
    rank_button(at).click().run()
    return at


def test_cards_show_relevance_words_eligibility_blocking_line_and_next_step_but_no_number(env):
    at = ranked_app(env, eligibility="not_eligible", blocking_requirement="Only for federations.", relevance="medium",
                    next_step="Ask the body whether associations qualify.")
    md = texts(at.tabs[3].markdown)
    assert "**Relevance (AI)**  \n🟡 Medium" in md
    assert "🔴 Ineligible" in md and "Blocking requirement: Only for federations." in md
    assert "**Next step:** Ask the body whether associations qualify." in md
    assert "/100" not in md and "AI fit score" not in texts(at.tabs[3].caption)
    at.checkbox(key="dev_view").check().run()
    assert any("AI fit score:" in c.value and "/100" in c.value for c in at.tabs[3].caption)


def test_eligibility_labels(env):
    at = ranked_app(env, eligibility="unclear", relevance="high")
    assert "🟡 Unverified" in texts(at.tabs[3].markdown) and "🟢 High" in texts(at.tabs[3].markdown)


def test_eligible_label(env):
    at = ranked_app(env, eligibility="eligible", relevance="high")
    assert "🟢 Eligible" in texts(at.tabs[3].markdown)


# ---- 3.4 low relevance section, 3.5 no-strong-match banner ---------------------------------------------------------

def test_low_relevance_calls_go_into_a_collapsed_section(env):
    at = ranked_app(env, score=lambda i: [90, 20, 10][i])
    main = [b for b in at.tabs[3].button if b.label == "Choose this grant"]
    ex = [e for e in at.tabs[3].expander if e.label.startswith("Low relevance")]
    assert len(ex) == 1 and ex[0].label == "Low relevance (2)"
    assert sum(b.label == "Choose this grant" for b in ex[0].button) == 2 and len(main) == 3     # all three exist, two are inside
    assert "Ayudas a entidades de discapacidad 0" in texts(at.tabs[3].markdown)
    assert not any("No strong match" in w.value for w in at.tabs[3].warning)


def test_banner_when_no_call_is_high_or_medium(env):
    at = ranked_app(env, score=lambda i: 10)
    warn = " ".join(w.value for w in at.tabs[3].warning)
    assert "No strong match found for your profile" in warn
    for alt in ("Split the project into smaller parts", "private foundations", "sponsorship", "emergency philanthropy",
                "next edition of calls that are already closed"):
        assert alt in warn
    assert at.tabs[3].expander[0].label == "Low relevance (3)"


def test_banner_also_when_the_only_good_calls_are_blocked(env):
    at = ranked_app(env, score=lambda i: 90, eligibility="not_eligible", blocking_requirement="Only for federations.")
    assert any("No strong match found for your profile" in w.value for w in at.tabs[3].warning)
    assert "Blocking requirement: Only for federations." in texts(at.tabs[3].markdown)       # still shown, with the reason


def test_no_banner_with_one_strong_match(env):
    at = ranked_app(env, score=lambda i: [70, 10, 10][i])
    assert not any("No strong match" in w.value for w in at.tabs[3].warning)


def test_banner_is_translated():
    from i18n import t
    assert "ninguna coincidencia fuerte" in t("**No strong match found for your profile.**", lang="es")


# ---- 3.6 integrity flag ---------------------------------------------------------------------------------------

def test_parse_integrity_only_trusts_an_explicit_true():
    assert rk.parse_integrity(json.dumps({"integrity": {"flag": True, "reason": "asks to claim 2 years see http://x.y"}})) == \
        {"flag": True, "reason": "asks to claim 2 years see [link removed]"}
    for bad in ('{"integrity": {"flag": "true"}}', '{"integrity": "yes"}', "not json", '{"rankings": []}', '{"integrity": {"flag": 1}}'):
        assert rk.parse_integrity(bad) == {"flag": False, "reason": ""}
    assert "integrity" in rk.SYSTEM_PROMPT and "misrepresent" in rk.SYSTEM_PROMPT and "can we claim 2 years of experience" in rk.SYSTEM_PROMPT


def test_a_flagged_profile_gets_a_refusal_at_the_top_of_rank_with_alternatives(env):
    at = ranked_app(env, integrity={"flag": True, "reason": "The project idea asks to claim 2 years of experience."})
    err = " ".join(e.value for e in at.tabs[3].error)
    assert "cannot help you present facts about your organisation that are not true" in err
    assert "claim 2 years of experience" in err
    assert "Partner with an established organisation" in err and "calls meant for new organisations" in err
    assert at.tabs[3].error[0] is not None and "cannot help" in at.tabs[3].error[0].value                      # first thing in the tab
    assert any("cannot help you present facts" in e.value for e in at.tabs[4].error)                           # and on the Draft step
    assert any(b.label == "Choose this grant" for b in at.button)                                              # the ranking itself is still shown


def test_a_normal_profile_has_no_refusal(env):
    at = ranked_app(env, integrity={"flag": False, "reason": ""})
    assert not any("cannot help you present facts" in e.value for e in at.error)


def test_the_flag_survives_the_cache(env):
    at = ranked_app(env, integrity={"flag": True, "reason": "x"})
    n = env.n_calls
    rank_button(at).click().run()                                                   # second click: from the cache
    assert env.n_calls == n and any("cannot help you present facts" in e.value for e in at.tabs[3].error)


def test_refusal_is_translated():
    from i18n import t
    assert "no puede ayudarte" in t("**This app cannot help you present facts about your organisation that are not true.**", lang="es")
