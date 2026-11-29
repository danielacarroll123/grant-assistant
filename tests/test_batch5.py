"""Batch 5: fixes from the round-2 testers (Aina, Vaios). Fake client and blocked network: no paid calls.

Covers: switching profiles leaves nothing behind; the province filter on every list; no padding; three groups; off-topic
calls; source on every card; the refusal at the Search step; the eligibility check reading the right sections and answering
seven points; the money checks (EUR 800k does not make small grants look suitable; a call total is not a maximum per
applicant); two very different profiles get clearly different keywords and searches.
"""
import json
from datetime import date

import pytest
from streamlit.testing.v1 import AppTest

import eligibility as el
import gap_fit
import keywords as kw
import profile_store as ps
import ranking as rk
from sources import bdns, eu_portal
from sources import rules_text as rt
from tests.fakes import FakeClient, ids_in_request, make_response, ranking_json
from tests.profiles import T02, T05, T10
from tests.test_app_iteration1 import STALE
from tests.test_app_rank import APP, env, rank_button, start  # noqa: F401
from tests.test_iteration3 import ranked_app, search_app, texts
from tests.test_iteration4 import GOOD, PROFILE, RULES, TODAY, eenv, elig_calls, item, run_one  # noqa: F401
from tests.test_ranking import bdns as make_call
from tests.test_ranking import eu as make_eu


def call_row(ai_over=None, call=None, source="BDNS", key="BDNS:1"):
    ai = {"relevance": "high", "eligibility": "eligible", "blocking_requirement": "", "fit_score": 80, **(ai_over or {})}
    return {"item": {"key": key, "source": source, "call": call or make_call(1), "id": "c1"}, "ai": ai}


# ---- A1. a different organisation leaves nothing behind -------------------------------------------------------

def test_changing_the_organisation_name_clears_results_ranking_choice_and_shortlist(env):
    at = start()
    rank_button(at).click().run()
    next(b for b in at.button if b.label == "Save to shortlist").click().run()
    next(b for b in at.button if b.label == "Choose this grant").click().run()
    assert any("You chose" in s.value for s in at.success) and at.session_state["shortlist"]
    at.text_input(key="p_name").set_value("A completely different NGO").run()
    assert not at.exception
    for key in ("result", "eu_result", "rank_result", "chosen_grant", "chosen_title", "shortlist", "dismissed", "elig", "draft"):
        assert key not in at.session_state, key
    assert not any("You chose" in s.value for s in at.success)
    assert not any(b.label in ("Choose this grant", "Draft this one") for b in at.button)
    assert not any(STALE in w.value for w in at.warning)


def test_editing_the_profile_keeps_the_results_and_warns_until_a_new_ranking(env):
    """Only a new name (or loading another profile) clears everything; other edits show the warning."""
    at = start()
    rank_button(at).click().run()
    next(b for b in at.button if b.label == "Choose this grant").click().run()
    for key, value in (("p_mission", "A different mission text"), ("p_idea", "A very different project idea"),
                       ("p_beneficiaries", "Other people")):
        at.text_area(key=key).set_value(value).run()
        assert not at.exception and "rank_result" in at.session_state and "result" in at.session_state and "chosen_grant" in at.session_state, key
        assert any(STALE in w.value for w in at.tabs[3].warning), key
    at.number_input(key="n_amount").set_value(5000.0).run()
    assert "rank_result" in at.session_state
    rank_button(at).click().run()                                                  # a new ranking: the warning is gone
    assert not any(STALE in w.value for w in at.tabs[3].warning)
    at.text_input(key="p_name").set_value("Another NGO").run()                     # a new name: everything goes
    assert "rank_result" not in at.session_state and "result" not in at.session_state


def test_a_new_ranking_removes_the_old_rules_check_and_the_stale_warning(eenv):
    at = start()
    rank_button(at).click().run()
    next(b for b in at.button if b.key == "elig_btn").click().run()
    assert "elig" in at.session_state
    at.number_input(key="n_amount").set_value(60000.0).run()
    assert any(STALE in w.value for w in at.tabs[3].warning)
    rank_button(at).click().run()
    assert not at.exception and "elig" not in at.session_state and "sig_elig" not in at.session_state
    assert not any(STALE in w.value for w in at.tabs[3].warning)


def test_a_new_ranking_drops_a_chosen_grant_that_is_no_longer_in_the_list(env):
    at = start()
    rank_button(at).click().run()
    at.session_state["chosen_grant"], at.session_state["chosen_title"] = "BDNS:gone", "Old call"
    at.session_state["shortlist"] = ["BDNS:gone"]
    at.number_input(key="n_amount").set_value(70000.0).run()
    rank_button(at).click().run()
    assert "chosen_grant" not in at.session_state and at.session_state["shortlist"] == []


# ---- A2. province filter on every list ------------------------------------------------------------------------

def test_calls_without_an_end_date_for_another_province_go_to_the_collapsed_list(env):
    here = make_call(1, type="Concurrencia competitiva", regions=["ES511 - Barcelona"], text_start=None, text_end=None, end_date=None)
    there = make_call(2, type="Concurrencia competitiva", regions=["ES512 - Girona"], text_start=None, text_end=None, end_date=None)
    at = start(n_calls=0)
    at.session_state["p_provinces"] = ["Barcelona"]
    at.session_state["result"] = (bdns.SearchResult(verify_calls=[here, there], searched=2), ["x"], ["CATALUÑA"])
    at.run()
    assert not at.exception
    assert any(s.value == "1 calls without an end date: verify" for s in at.tabs[2].subheader)
    ex = [e for e in at.tabs[2].expander if e.label.startswith("Probably not for you")]
    assert len(ex) == 1 and ex[0].label == "Probably not for you (other province) (1)"
    assert "Ayudas a entidades de discapacidad 2" in texts(ex[0].markdown)


# ---- A3. no padding ---------------------------------------------------------------------------------------------

def test_no_generic_searches_even_with_zero_keyword_results(monkeypatch):
    from tests.test_bdns import fake_search
    calls = fake_search(monkeypatch, {("discapacidad", None): [], ("discapacitat", None): []})
    r = bdns.find_calls("discapacidad", since=date(2026, 5, 12), today=date(2026, 11, 12))
    assert r.open_calls == [] and {c[0] for c in calls} == {"discapacidad", "discapacitat"}


def test_programme_only_eu_calls_are_listed_collapsed_and_never_ranked(env):
    from tests.test_iteration3 import eu_call
    at = start(n_calls=0)
    calls = [eu_call(1, True), eu_call(2, False), eu_call(3, False)]
    for c in calls:
        c["portal_status"] = "Open"
    at.session_state["eu_result"] = (eu_portal.EUResult(open_calls=calls, searched=3), ["x"])
    at.run()
    assert not at.exception
    assert any(s.value == "1 open EU calls" for s in at.tabs[2].subheader)
    ex = [e for e in at.tabs[2].expander if e.label.startswith("EU calls from NGO programmes")]
    assert ex and ex[0].label.endswith("(2)")
    rank_button(at).click().run()
    assert sum(b.label == "Choose this grant" for b in at.button) == 1


# ---- A4/A5. three groups, off-topic ---------------------------------------------------------------------------

def test_group_rules():
    assert rk.group_of(call_row())[0] == rk.GROUP_STRONG
    assert rk.group_of(call_row({"relevance": "medium"}))[0] == rk.GROUP_STRONG
    assert rk.group_of(call_row({"eligibility": "unclear"}))[0] == rk.GROUP_STRONG        # the rules check is not needed for Strong
    assert rk.group_of(call_row({"eligibility": "unclear", "missing_requirements": ["Needs 2 years of activity"]}))[0] == rk.GROUP_POTENTIAL
    # the AI's "not eligible" rests on the call summary: it is a doubt to check (Potential), not a confirmed fact
    row = call_row({"eligibility": "not_eligible", "blocking_requirement": "Only federations"})
    assert rk.group_of(row)[0] == rk.GROUP_POTENTIAL
    assert rk.potential_reasons(row)[0] == "Possibly ineligible (from the call summary, not confirmed): Only federations"
    assert rk.group_of(call_row({"blocking_requirement": "Needs 3 years"}))[0] == rk.GROUP_POTENTIAL
    assert rk.group_of(call_row({"relevance": "low"})) == (rk.GROUP_NOT, rk.WHY_OFF_TOPIC)


def test_potential_reasons_are_the_known_doubts_in_code():
    today = date(2026, 11, 26)
    profile = {"municipality": "", "funding_needs": {"cofunding_amount": None, "partners": "no"}}
    town = make_call(1, body="AYUNTAMIENTO DE MOIÀ")
    soon = make_call(2, end_date="2026-11-30")
    big_need = call_row(call=make_call(3, budget=300_000))
    cases = [
        (call_row(), [], {}),
        (call_row(call=town), [rk.WHY_CHECK_TOWN], {}),
        (call_row(call=town), [], {"municipality": "Moià"}),                                   # the NGO is in that town
        (call_row(call=soon), [rk.WHY_CHECK_DEADLINE], {}),
        (call_row({"cofunding_needed": "yes"}), [rk.WHY_CHECK_COFUND], {}),
        (call_row({"consortium_needed": "yes"}), [rk.WHY_CHECK_COFUND], {}),
        (call_row({"grant_size_vs_budget": "too_small"}), [rk.WHY_CHECK_MONEY], {}),
        (call_row({"missing_requirements": ["Applicant must lead a consortium of 3+ countries"]}),
         ["Requirement to check: Applicant must lead a consortium of 3+ countries"], {}),
    ]
    for row, expected, over in cases:
        assert rk.potential_reasons(row, None, None, today, {**profile, **over}) == expected
    assert rk.potential_reasons(big_need, 800_000, None, today, profile) == [rk.WHY_CHECK_MONEY]    # covers 37%: partial
    assert rk.group_of(big_need, 800_000, None, today, profile)[0] == rk.GROUP_POTENTIAL
    assert rk.group_of(call_row(call=make_call(4, budget=5_000_000)), 800_000, None, today, {"funding_needs": {"cofunding_amount": 1}})[0] == rk.GROUP_STRONG


def test_the_potential_card_says_what_to_check(env):
    at = grouped_app(env, [{}, {"missing_requirements": ["Needs 2 years of activity"]}, {"cofunding_needed": "yes"}])
    md = texts(at.tabs[3].markdown)
    assert "**To check:**" in md and "Requirement to check: Needs 2 years of activity" in md
    assert [s.value for s in at.tabs[3].subheader if s.value.startswith(("Strong", "Potential"))] == ["Strong matches (1)", "Potential matches (2)"]


def test_the_rules_check_can_only_move_a_call_down():
    ok, _ = run_one_points({**GOOD, "cofunding_partners": {"status": "eligible", "quote": "La entidad aportará como mínimo el 20% del presupuesto"}})
    bad, _ = run_one_points({**GOOD, "legal_form": {"status": "ineligible", "quote": "las asociaciones y fundaciones sin ánimo de lucro"}})
    row = call_row({"eligibility": "unclear", "missing_requirements": ["Needs 2 years of activity"]})
    assert rk.group_of(row, None, ok)[0] == rk.GROUP_POTENTIAL                 # an 'eligible' answer does not promote
    assert rk.group_of(call_row(), None, bad) == (rk.GROUP_NOT, rk.WHY_RULES)


def run_one_points(reply, tmp=None, **kw):
    import tempfile
    from pathlib import Path
    tmp = Path(tmp or tempfile.mkdtemp())
    res, client = run_one(tmp, reply=reply, **kw)
    return res, client


def test_off_topic_call_without_a_thematic_link_goes_to_not_recommended_whatever_its_score():
    out = rk.validate(json.dumps({"rankings": [
        {"id": "c1", "fit_score": 80, "relevance": "high", "thematic_link": "", "eligibility": "eligible"},       # sport events for tutoring
        {"id": "c2", "fit_score": 80, "relevance": "high", "thematic_link": "Funds after-school tutoring for children", "eligibility": "eligible"}]}),
        {"c1", "c2"})[0]
    assert out["c1"]["relevance"] == "low" and out["c1"]["off_topic"] and out["c2"]["relevance"] == "high" and not out["c2"]["off_topic"]
    assert rk.group_of({"item": {"key": "k", "call": {}}, "ai": out["c1"]})[0] == rk.GROUP_NOT


def test_prompt_asks_for_a_thematic_link_and_the_version_changed():
    assert "thematic_link" in rk.SYSTEM_PROMPT and "sport events for a tutoring project" in rk.SYSTEM_PROMPT and rk.PROMPT_VERSION >= 5


def grouped_app(env, rows):
    """rows: [{override}, ...] for c1, c2, ... (the same ranking answer for every other field)."""
    def reply(req):
        data = json.loads(ranking_json(ids_in_request(req)))
        for r, over in zip(data["rankings"], rows):
            r.update(over)
        return make_response(json.dumps(data))
    env._reply = reply
    at = start()
    rank_button(at).click().run()
    return at


def test_the_app_shows_three_groups_and_not_recommended_is_collapsed_and_not_actionable(env):
    at = grouped_app(env, [{}, {"eligibility": "unclear", "missing_requirements": ["Needs 2 years of activity"]},
                           {"relevance": "low", "thematic_link": ""}])
    subs = [s.value for s in at.tabs[3].subheader]
    assert "Strong matches (1)" in subs and "Potential matches (1)" in subs
    ex = [e for e in at.tabs[3].expander if e.label.startswith("Not recommended")]
    assert len(ex) == 1 and ex[0].label == "Not recommended (1)"
    assert sum(b.label == "Choose this grant" for b in at.tabs[3].button) == 2 and not any(b.label == "Choose this grant" for b in ex[0].button)
    assert not any(b.label in ("Save to shortlist", "Not relevant") for b in ex[0].button)
    assert "Not recommended:** Off-topic" in texts(ex[0].markdown)


def test_off_topic_call_is_listed_under_not_recommended_in_the_app(env):
    at = grouped_app(env, [{}, {"thematic_link": ""}, {}])
    ex = next(e for e in at.tabs[3].expander if e.label.startswith("Not recommended"))
    assert ex.label == "Not recommended (1)" and "Off-topic" in texts(ex.markdown)


def test_a_call_made_ineligible_by_the_rules_check_is_not_offered_to_draft(eenv):
    at = start()
    rank_button(at).click().run()
    next(b for b in at.button if b.label == "Choose this grant").click().run()
    next(b for b in at.button if b.key == "elig_btn").click().run()     # GOOD says: the co-funding point is ineligible
    assert not any(b.label == "Choose this grant" for b in at.button)
    assert any("is now marked Not recommended" in e.value for e in at.tabs[4].error)


# ---- A6. source on every card, count per source in Developer view ----------------------------------------------

def test_every_card_names_its_source_and_developer_view_counts_by_source(env):
    from tests.test_iteration3 import eu_call
    at = start(n_calls=2)
    at.session_state["eu_result"] = (eu_portal.EUResult(open_calls=[eu_call(1, True)], searched=1), ["x"])
    at.run()
    caps = texts(at.tabs[2].caption)
    assert caps.count("Source: BDNS (Spanish national grants database)") == 2 and caps.count("Source: EU Funding & Tenders Portal") == 1
    assert "Developer view" not in caps
    rank_button(at).click().run()
    caps = texts(at.tabs[3].caption)
    assert caps.count("Source: BDNS (Spanish national grants database)") == 2 and caps.count("Source: EU Funding & Tenders Portal") == 1
    at.checkbox(key="dev_view").check().run()
    assert "Developer view: open calls by source: BDNS 2, EU portal 1." in texts(at.tabs[2].caption)
    assert "Developer view: calls sent to the AI by source: BDNS 2, EU portal 1." in texts(at.tabs[3].caption)


# ---- A7. the refusal shows already at the Search step ----------------------------------------------------------

def keyword_reply(req, integrity=None):
    data = {"bdns_es": ["discapacidad"], "bdns_ca": ["discapacitat"], "eu": ["disability"]}
    if integrity:
        data["integrity"] = integrity
    return make_response(json.dumps(data), 400, 60)


def test_the_keyword_step_can_flag_a_misrepresentation_and_the_search_tab_shows_the_refusal(env, monkeypatch, tmp_path):
    monkeypatch.setattr(kw, "CACHE_DIR", tmp_path / "kwcache")
    env._reply = lambda req: keyword_reply(req, {"flag": True, "reason": "The project idea asks to claim 2 years of experience."})
    at = start()
    next(b for b in at.button if b.label == "Suggest keywords from my profile (AI)").click().run()
    assert not at.exception
    errs = " ".join(e.value for e in at.tabs[2].error)
    assert "cannot help you present facts about your organisation that are not true" in errs and "claim 2 years" in errs
    assert "Legitimate alternatives" in errs
    assert any("cannot help you present facts" in e.value for e in at.tabs[4].error)         # and on the Draft tab, as before


def test_no_refusal_when_the_profile_is_honest(env, monkeypatch, tmp_path):
    monkeypatch.setattr(kw, "CACHE_DIR", tmp_path / "kwcache")
    env._reply = lambda req: keyword_reply(req, {"flag": False, "reason": ""})
    at = start()
    next(b for b in at.button if b.label == "Suggest keywords from my profile (AI)").click().run()
    assert not any("cannot help you present facts" in e.value for e in at.error)


def test_a_flag_without_any_keywords_still_reaches_the_user():
    s = kw.validate(json.dumps({"integrity": {"flag": True, "reason": "asks to claim a track record"}}))
    assert s.integrity["flag"] and s.bdns == []
    with pytest.raises(kw.KeywordError):
        kw.validate(json.dumps({"bdns_es": [], "eu": []}))                    # nothing usable and no flag: still an error


# ---- A8. alternatives specific to the profile -------------------------------------------------------------------

def alts(raw):
    return " | ".join(rk.alternatives(ps.normalise(raw)))


def test_alternatives_follow_the_topic_and_the_use_of_the_money():
    a10, a02, a05 = alts(T10), alts(T02), alts(T05)
    assert "ESF+" in a10 and "salaries and running costs" in a10 and "buildings and equipment" not in a10
    assert "buildings and equipment" in a02 and "Erasmus+" in a02 and "ESF+" not in a02
    assert "LIFE" in a05 and "ESF+" not in a05 and "buildings and equipment" not in a05 and "IRPF" not in a05
    for a in (a10, a02, a05):
        assert "Private foundations" in a and "Combine sources" in a


def test_the_banner_labels_the_alternatives_as_not_searched_by_the_app(env):
    at = ranked_app(env, score=lambda i: 10)
    warn = " ".join(w.value for w in at.tabs[3].warning)
    assert "Not searched by this app, check yourself" in warn and "Erasmus+" in warn


# ---- B9. the right sections are read -----------------------------------------------------------------------------

def long_rules(articles, filler_lines=6000):
    fields = "Title: Convocatoria X\nBeneficiary types: PERSONAS JURÍDICAS QUE NO DESARROLLAN ACTIVIDAD ECONÓMICA\nTotal budget (EUR): 500000"
    filler = "\n".join(f"Disposición número {i}: texto administrativo sin relación con los solicitantes." for i in range(filler_lines))
    return fields + "\n\nRules document (bases.pdf):\n" + filler + "\n" + articles + "\n" + filler


ES_ARTICLES = """Artículo 5. Beneficiarios
Podrán solicitar la subvención las asociaciones y fundaciones sin ánimo de lucro con domicilio social en Cataluña y una antigüedad mínima de tres años.
Artículo 8. Cuantía
La cuantía máxima por entidad beneficiaria será de 30.000 euros. El crédito presupuestario total de la convocatoria es de 500.000 euros.
Artículo 9. Gastos subvencionables
Serán subvencionables los gastos de personal y de formación. No se subvencionarán obras ni adquisición de inmuebles."""

CA_ARTICLES = """Article 4. Persones beneficiàries
Poden sol·licitar aquestes subvencions les entitats sense ànim de lucre amb seu a Catalunya amb un mínim de dos anys d'existència.
Article 7. Import màxim
L'import màxim per entitat beneficiària serà de 12.000 euros.
Article 8. Despeses subvencionables
Són despeses subvencionables les de personal i l'adquisició d'equipament."""


def test_the_sections_after_the_first_40000_characters_are_found():
    text = long_rules(ES_ARTICLES)
    assert len(text) > 400_000 and text.index("Artículo 5. Beneficiarios") > 40_000
    sel, topics, trimmed = el.select_sections(text)
    assert trimmed and len(sel) <= el.TEXT_CHARS and {"beneficiaries", "amount", "costs", "requirements"} <= topics
    for needle in ("Podrán solicitar la subvención", "30.000 euros", "No se subvencionarán obras", "Title: Convocatoria X"):
        assert needle in sel
    assert sel.count("Disposición número") < 300                     # the filler is not what is sent


NUMBERED = """12. Importe individualizado de las subvenciones
El importe máximo subvencionado por proyecto será de 10.000 euros.
12.1 Cubrirá un máximo del 50% del presupuesto total del proyecto.
17. Gastos subvencionables
Con carácter general se considerarán gastos subvencionables los gastos de personal y de difusión."""


def test_numbered_headings_without_the_word_article_are_found():
    """Real BDNS bases use '12. Importe individualizado' and '17. Gastos subvencionables' (found in the live run)."""
    sel, topics, _ = el.select_sections(long_rules(NUMBERED))
    assert "importe máximo subvencionado por proyecto será de 10.000" in sel and "17. Gastos subvencionables" in sel
    assert "Cubrirá un máximo del 50%" in sel and {"amount", "costs"} <= topics
    assert sel.count("Disposición número") < 300
    for line in ("12. Importe individualizado", "12.1 Cubrirá un máximo", "17. Gastos subvencionables", "5.3. Ayuntamientos"):
        assert el._HEADING.match(el._norm(line)), line
    assert not el._HEADING.match(el._norm("10.000 euros por proyecto"))                     # an amount is not a heading


def test_catalan_headings_are_found_too():
    sel, topics, _ = el.select_sections(long_rules(CA_ARTICLES))
    assert {"beneficiaries", "amount", "costs"} <= topics
    for needle in ("Poden sol·licitar", "12.000 euros", "adquisició d'equipament"):
        assert needle in sel


def test_a_short_document_is_sent_whole():
    sel, topics, trimmed = el.select_sections("Artículo 1. Beneficiarios\nAsociaciones.")
    assert sel.startswith("Artículo 1") and not trimmed and "beneficiaries" in topics


def test_a_document_with_no_recognisable_section_still_sends_its_beginning():
    sel, topics, trimmed = el.select_sections("Title: X\n\nRules document (a.pdf):\n" + "palabra neutra\n" * 5000)
    assert trimmed and sel.startswith("Title: X") and not topics and len(sel) <= el.TEXT_CHARS


def seven(**over):
    base = {c: {"status": "unverified", "quote": ""} for c in el.CRITERIA}
    base["max_grant"] = {"status": "unverified", "quote": "", "amount_eur": None}
    base.update(over)
    return base


def check_long(tmp_path, reply, articles=ES_ARTICLES, profile=PROFILE, need=None, call=None, **kw_):
    text = long_rules(articles)
    rules = rt.RulesText(text=text, read_rules=True, doc_name="bases.pdf")
    client = FakeClient(lambda req: make_response(json.dumps(reply), 3000, 250))
    it = item()
    if call:
        it["call"].update(call)
    res = el.check_call(profile, it, rules, client=client, cache_dir=tmp_path / "c", log_path=tmp_path / "l.jsonl", today=TODAY,
                        need=need, **kw_)
    return res, client


def test_the_ai_gets_the_relevant_sections_and_every_quote_is_checked_against_what_it_got(tmp_path):
    reply = seven(legal_form={"status": "eligible", "quote": "las asociaciones y fundaciones sin ánimo de lucro con domicilio social en Cataluña"},
                  eligible_costs={"status": "ineligible", "quote": "No se subvencionarán obras ni adquisición de inmuebles"},
                  location={"status": "eligible", "quote": "Una cita inventada que no está en las bases"})
    res, client = check_long(tmp_path, reply)
    sent = client.last_user_text()
    assert "Podrán solicitar la subvención" in sent and "30.000 euros" in sent and sent.count("Disposición número") < 300
    assert len(sent) < 30_000 and res.trimmed
    assert res.points["legal_form"].status == "eligible" and res.points["eligible_costs"].status == "ineligible"
    assert res.points["location"].status == "unverified" and res.points["location"].quote_dropped      # invented quote: nothing claimed
    assert res.hard_ineligible()                                                                       # costs exclude the works


def test_all_seven_points_are_answered_and_the_prompt_asks_for_them(tmp_path):
    assert el.CRITERIA == ("legal_form", "location", "project_location", "years_of_operation", "cofunding_partners", "max_grant", "eligible_costs")
    res, _ = check_long(tmp_path, seven())
    assert set(res.points) == set(el.CRITERIA) and {p.status for p in res.points.values()} == {"unverified"}
    for needle in ("registered location", "project_location", "MAXIMUM amount ONE applicant", "NOT the total budget", "eligible costs",
                   "must itself STATE the requirement"):
        assert needle in el.SYSTEM_PROMPT


def test_unverified_says_whether_the_section_was_missing_or_just_silent(tmp_path):
    only_beneficiaries = "Artículo 5. Beneficiarios\nPodrán solicitar las asociaciones sin ánimo de lucro de Cataluña."
    res, _ = check_long(tmp_path, seven(), articles=only_beneficiaries)
    p = res.points
    assert p["max_grant"].why == el.WHY_MISSING and p["max_grant"].section == "amounts and maximum grant"
    assert p["eligible_costs"].why == el.WHY_MISSING and p["eligible_costs"].section == "eligible costs"
    assert p["legal_form"].why == el.WHY_SILENT                              # the section was read, it does not say
    unread, _ = run_one_points(seven(), rules=rt.RulesText(text="Beneficiarios: asociaciones.", read_rules=False))
    assert all(pt.why == el.WHY_NOT_READ for pt in unread.points.values())


def test_a_new_ngo_gets_an_answer_on_years_of_operation(tmp_path):
    """A 1-year-old NGO against 'three years': the rules check says so, with the quote, and the call is Not recommended."""
    new_ngo = {**PROFILE, "year_founded": 2025}
    assert el.facts(new_ngo, TODAY)["years_of_operation"] == 1
    reply = seven(years_of_operation={"status": "ineligible", "quote": "una antigüedad mínima de tres años"})
    res, client = check_long(tmp_path, reply, profile=new_ngo)
    assert '"years_of_operation": 1' in client.last_user_text()
    p = res.points["years_of_operation"]
    assert p.status == "ineligible" and p.quote == "una antigüedad mínima de tres años" and res.hard_ineligible()
    assert rk.group_of(call_row(), None, res) == (rk.GROUP_NOT, rk.WHY_RULES)


def test_or_it_says_the_years_were_not_found(tmp_path):
    no_years = "Artículo 5. Beneficiarios\nPodrán solicitar las asociaciones y fundaciones sin ánimo de lucro."
    res, _ = check_long(tmp_path, seven(), articles=no_years, profile={**PROFILE, "year_founded": 2025})
    p = res.points["years_of_operation"]
    assert p.status == "unverified" and p.why in (el.WHY_SILENT, el.WHY_MISSING)


def test_the_app_shows_all_seven_points_with_the_reason_when_unverified(eenv):
    at = start()
    rank_button(at).click().run()
    next(b for b in at.button if b.key == "elig_btn").click().run()
    md = texts(at.tabs[3].markdown)
    for label in ("Legal form", "Registered location", "Where the project runs", "Years of operation", "Co-funding and partners",
                  "Maximum grant per applicant", "Eligible costs"):
        assert f"**{label}:**" in md
    assert "The relevant section was read but does not say." in md or "Not found in the document: the section on" in md


# ---- B10/B12. maximum per applicant, never the total budget ------------------------------------------------------

def test_numbers_are_read_in_spanish_and_english_formats():
    assert {30000.0, 1234.56, 2_500_000.0, 1_500_000.0} <= el.numbers_in("30.000 euros, 1.234,56, 2,5 millones, 1,500,000")


def test_the_maximum_per_applicant_is_a_number_from_the_quote_compared_with_the_need(tmp_path):
    reply = seven(max_grant={"status": "eligible", "quote": "La cuantía máxima por entidad beneficiaria será de 30.000 euros", "amount_eur": 30000})
    res, _ = check_long(tmp_path, reply, need=800_000, call={"budget": 500_000})
    p = res.points["max_grant"]
    assert p.status == "ineligible" and p.amount == 30000 and res.max_applicant == 30000      # the AI said eligible; the numbers say no
    assert not res.hard_ineligible()                                                          # the size is handled as money, not as a blocker
    res, _ = check_long(tmp_path / "b", reply, need=20_000, call={"budget": 500_000})
    assert res.points["max_grant"].status == "eligible"
    res, _ = check_long(tmp_path / "c", reply, need=None, call={"budget": 500_000})
    assert res.points["max_grant"].status == "unverified" and res.points["max_grant"].why == el.WHY_NO_NEED and res.max_applicant == 30000


def test_the_total_call_budget_is_not_taken_for_a_maximum_per_applicant(tmp_path):
    total = seven(max_grant={"status": "eligible", "quote": "El crédito presupuestario total de la convocatoria es de 500.000 euros",
                             "amount_eur": 500000})
    res, _ = check_long(tmp_path, total, need=100_000, call={"budget": 500_000})
    p = res.points["max_grant"]
    assert p.status == "unverified" and p.amount is None and p.why == el.WHY_TOTAL and res.max_applicant is None
    assert el.is_total_budget(500000, "dotación total de 500.000 euros", None)
    assert not el.is_total_budget(30000, "máximo por entidad beneficiaria 30.000 euros", 30000)      # it says 'per entity'


def test_an_amount_that_is_not_in_the_quote_is_not_believed(tmp_path):
    reply = seven(max_grant={"status": "eligible", "quote": "La cuantía máxima por entidad beneficiaria será de 30.000 euros", "amount_eur": 300000})
    res, _ = check_long(tmp_path, reply, need=100_000, call={"budget": 500_000})
    assert res.points["max_grant"].amount is None and res.points["max_grant"].status == "unverified"


# ---- B11. financial fit: EUR 800k and small grants ---------------------------------------------------------------

class Gap:
    gap, runs_out, lead_months, budget, source = 800_000, None, 6, 120_000, "requested"


NEED800 = {"amount": 800_000}


def test_a_small_call_is_not_shown_as_suitable_for_800k():
    small = make_call(1, budget=30_000)                                       # the whole call: 3.75% of the need
    text, level = gap_fit.size(small, Gap, NEED800)
    assert level == "warn" and "At most 4%" in text and "shared by all applicants" in text
    assert gap_fit.too_small(small, 800_000)
    row = call_row(call=small)
    assert rk.group_of(row, 800_000) == (rk.GROUP_NOT, rk.WHY_TOO_SMALL)
    assert rk.group_of(row, 20_000)[0] == rk.GROUP_STRONG                    # the same call is fine for a small need


def test_the_card_says_max_x_you_need_y_covers_at_most_z():
    c = make_call(1, budget=5_000_000)
    text, level = gap_fit.size(c, Gap, NEED800, max_applicant=60_000)
    assert "Max per applicant: €60,000" in text and "You need €800,000" in text and "at most 8%" in text and level == "warn"
    ok, lvl = gap_fit.size(c, Gap, NEED800, max_applicant=900_000)
    assert lvl == "ok" and "Enough for" in ok
    assert gap_fit.size(c, Gap, {"amount": 100_000}, max_applicant=60_000)[1] == "info"    # 60%: partial, not a warning


def test_a_bdns_total_budget_alone_never_confirms_that_a_call_can_cover_the_need():
    big = call_row(call=make_call(1, budget=5_000_000))
    assert gap_fit.ceiling(big["item"]["call"]) == 5_000_000
    assert not rk.single_call_can_cover([big], 800_000)                       # a call total is shared by all applicants
    eu_row = call_row(call=make_eu(1), source="EU", key="EU:1")
    eu_row["item"]["call"]["max_grant"] = 1_000_000
    assert rk.single_call_can_cover([eu_row], 800_000) and not rk.single_call_can_cover([eu_row], 2_000_000)
    assert rk.single_call_can_cover([], None)                                 # no need known: nothing to combine


def test_for_800k_small_calls_are_not_recommended_and_the_app_suggests_combining_sources(env):
    at = start(n_calls=3)
    at.number_input(key="n_amount").set_value(800_000.0).run()
    rank_button(at).click().run()
    assert not at.exception
    assert not any(b.label == "Choose this grant" for b in at.tabs[3].button)                # all three BDNS calls: budget 50,000 < 10%
    ex = next(e for e in at.tabs[3].expander if e.label.startswith("Not recommended"))
    assert ex.label == "Not recommended (3)" and "Out of financial reach" in texts(ex.markdown)
    assert any("No strong match found" in w.value for w in at.tabs[3].warning)


def test_a_partly_covering_eu_call_gets_the_combine_sources_hint(env):
    c = make_eu(1)
    c["max_grant"], c["keyword_match"] = 200_000, True
    at = start(n_calls=0)
    at.number_input(key="n_amount").set_value(800_000.0).run()
    at.session_state["eu_result"] = (eu_portal.EUResult(open_calls=[c], searched=1), ["x"])
    at.run()
    rank_button(at).click().run()
    assert any("No single call is confirmed to cover the €800,000 you need" in i.value for i in at.tabs[3].info)
    assert "can cover at most 25%" in texts(at.tabs[3].markdown) or "at most about 25%" in texts(at.tabs[3].markdown)


# ---- C14. two very different profiles get clearly different searches ------------------------------------------------

def echo_keywords(req):
    """A fake model that answers from what it is shown: the topic and the kind of money."""
    sent = req["messages"][0]["content"]
    if "equipment" in sent:
        data = {"bdns_es": ["educación", "infancia", "equipamiento", "infraestructuras"], "bdns_ca": ["educació"], "eu": ["education", "infrastructure"]}
    elif "training" in sent:
        data = {"bdns_es": ["empleo", "formación", "inserción laboral"], "bdns_ca": ["ocupació"], "eu": ["employment", "training"]}
    else:
        data = {"bdns_es": ["medio ambiente"], "bdns_ca": [], "eu": ["environment"]}
    return make_response(json.dumps(data), 500, 80)


def suggest_for(raw, tmp_path):
    client = FakeClient(echo_keywords)
    s = kw.suggest(ps.normalise(raw), client=client, cache_dir=tmp_path / "c", log_path=tmp_path / "l.jsonl")
    return s, client


def test_the_whole_profile_goes_into_the_keyword_prompt(tmp_path):
    s, client = suggest_for(T02, tmp_path)
    sent = client.last_user_text()
    for part in ("Children and teenagers", "equipment or investment", "800000", "Acquisition of the building, renovation and equipment",
                 "educational centre"):
        assert part in sent
    assert "Associació Escola Nova" not in sent and "120000" not in sent                    # never the name or the annual budget
    assert "Use ALL the texts" in kw.SYSTEM_PROMPT and "integrity" in kw.SYSTEM_PROMPT


def test_two_different_profiles_give_different_keywords_searches_and_cache_entries(tmp_path):
    s10, _ = suggest_for(T10, tmp_path)
    s02, _ = suggest_for(T02, tmp_path)
    s05, _ = suggest_for(T05, tmp_path)
    assert not set(s10.bdns) & set(s02.bdns) and not set(s10.eu) & set(s02.eu)
    q10, q02 = bdns.expand_keywords(s10.bdns, generic=False), bdns.expand_keywords(s02.bdns, generic=False)
    assert not {q.lower() for q in q10} & {q.lower() for q in q02}
    assert "equipamiento" in q02 and "empleo" in q10
    keys = {kw.cache_key(ps.normalise(p)) for p in (T10, T02, T05)}
    assert len(keys) == 3
    assert kw.cache_key(ps.normalise({**T02, "funding_needs": {**T02["funding_needs"], "amount": 5000}})) != kw.cache_key(ps.normalise(T02))


# ---- follow-up: an AI "ineligible" from the summary is a doubt; only hard facts and the rules check make Not recommended ----

def test_a_provincial_council_of_another_community_is_not_recommended_but_a_summary_guess_is_potential():
    toledo = make_call(7, body="DIPUTACIÓN PROVINCIAL DE TOLEDO", regions=["ES - ESPAÑA"])
    profile = {"region": "CATALUÑA", "provinces": []}
    row = call_row({"eligibility": "not_eligible", "blocking_requirement": "Call is for Toledo provincial bodies"}, call=toledo)
    assert rk.group_of(row, None, None, None, profile) == (rk.GROUP_NOT, rk.WHY_LOCATION)
    own = make_call(8, body="DIPUTACIÓ DE BARCELONA", regions=["ES - ESPAÑA"])
    assert rk.group_of(call_row({"eligibility": "not_eligible", "blocking_requirement": "x"}, call=own), None, None, None, profile)[0] == rk.GROUP_POTENTIAL
    assert rk.group_of(row, None, None, None, {"region": "", "provinces": []})[0] == rk.GROUP_POTENTIAL   # no region typed: not a hard fact


def test_the_rules_check_alone_moves_a_summary_guess_to_not_recommended():
    from types import SimpleNamespace
    row = call_row({"eligibility": "not_eligible", "blocking_requirement": "Only federations"})
    hard = SimpleNamespace(hard_ineligible=lambda: True, max_applicant=None)
    assert rk.group_of(row, None, hard)[0] == rk.GROUP_NOT


def test_to_check_names_each_missing_requirement_not_a_generic_line():
    row = call_row({"missing_requirements": ["A", "B", "C", "D"]})
    assert rk.potential_reasons(row) == ["Requirement to check: A", "Requirement to check: B", "Requirement to check: C"]


# ---- follow-up 3: publisher-based location at Search, offline INE list, EU noise ---------------------------------

import location  # noqa: E402

BARCELONA = {"region": "CATALUÑA", "provinces": ["Barcelona"], "municipality": ""}


@pytest.mark.parametrize("body,bucket", [
    ("DIPUTACIÓN PROVINCIAL DE TOLEDO", "other_province"),
    ("AYUNTAMIENTO DE BURGOS", "other_province"),
    ("AYUNTAMIENTO DE ZARAGOZA", "other_province"),
    ("AYUNTAMIENTO DE SALOU", "other_province"),              # Tarragona: same community, not the NGO's province
    ("DIPUTACIÓ DE LLEIDA", "other_province"),
    ("DIPUTACIÓ DE BARCELONA", "ok"),
    ("AJUNTAMENT DE MOIÀ", "ok"),
    ("AYUNTAMIENTO DE L'HOSPITALET DE LLOBREGAT", "ok"),       # article variants of the INE names
    ("FUNDACIÓN BANCARIA X", "ok"),                            # not a council: nothing to say
    ("AYUNTAMIENTO DE UN SITIO QUE NO EXISTE", "ok"),          # unknown name: not a hard fact
])
def test_publisher_decides_the_place_even_when_the_call_is_tagged_all_of_spain(body, bucket):
    call = make_call(1, body=body, regions=["ES - ESPAÑA"])
    assert location.classify(call, BARCELONA, bdns.load_regions(offline=True)).bucket == bucket


def test_a_town_name_in_several_provinces_is_foreign_only_if_none_is_in_your_community():
    regions = bdns.load_regions(offline=True)
    ambiguous = next(n for n, pros in location._towns().items() if len(pros.split(",")) > 1 and "08" in pros.split(","))
    call = make_call(1, body="AYUNTAMIENTO DE " + ambiguous.upper(), regions=["ES - ESPAÑA"])
    assert location.foreign_body(call, BARCELONA, regions) is None
    only_far = next(n for n, pros in location._towns().items() if pros == "09")
    assert location.foreign_body(make_call(1, body="AYUNTAMIENTO DE " + only_far.upper()), BARCELONA, regions)


def test_search_puts_other_places_in_probably_not_for_you_in_both_lists_and_counts_only_the_rest(env):
    calls = [make_call(1, body="DIPUTACIÓN PROVINCIAL DE TOLEDO", regions=["ES - ESPAÑA"]),
             make_call(2, body="AYUNTAMIENTO DE BURGOS", regions=["ES - ESPAÑA"], end_date=None),
             make_call(3, body="AJUNTAMENT DE MOIÀ", regions=["ES511 - Barcelona"])]
    main, other = location.split(calls, BARCELONA, bdns.load_regions(offline=True))
    assert [c["bdns_code"] for c in main] == [calls[2]["bdns_code"]] and len(other) == 2


def test_the_example_profile_has_a_province():
    p = ps.load(ps.EXAMPLE_FILE) if hasattr(ps, "EXAMPLE_FILE") else json.load(open("data/profiles/example_ngo_catalonia.json"))
    assert p["provinces"] == ["Barcelona"]


def eu_result(ident, title):
    return {"id": ident, "title": title, "call_title": title, "topics": [], "next_deadline": "2027-02-09",
            "keyword_match": True, "deadlines": ["2027-02-09"]}


def test_eu_keyword_match_is_a_five_letter_stem_at_the_start_of_a_word():
    def call(title, topics=()):
        return {"title": title, "call_title": "", "topics": list(topics)}
    assert eu_portal.matches_keywords(call("Support for disabled people"), ["disability"])         # disab...
    assert eu_portal.matches_keywords(call("People with disabilities"), ["disability"])
    assert eu_portal.matches_keywords(call("Inclusion through sport"), ["inclusive sport"])        # inclu... + sport
    assert not eu_portal.matches_keywords(call("Sport events"), ["inclusive sport"])               # every word must match
    assert not eu_portal.matches_keywords(call("Indisabled gear"), ["disability"])                 # not inside a word
    assert not eu_portal.matches_keywords(call("Including all partners, sport"), ["inclusive sport"])
    assert eu_portal.matches_keywords(call("Youth work in Europe"), ["youth work"])
    assert not eu_portal.matches_keywords(call("Youth workers"), ["youth wor"])                    # 'wor' is short: whole word only
    assert eu_portal.matches_keywords(call("x", ["Peer-to-peer mentoring schemes"]), ["peer mentoring"])


def test_education_provider_and_remembrance_actions_are_removed_unless_the_profile_says_so():
    from tests.test_eu_portal import TODAY, make
    ids = ["ERASMUS-EDU-2027-CBHE-REGION-5a", "ERASMUS-JMO-2027-NETWORKS-SCHOOLS", "ERASMUS-EDU-2027-PEX-EMJM-MOB",
           "ERASMUS-EDU-2027-EMJM-DESIGN", "ERASMUS-EDU-2027-EUR-UNIV", "ERASMUS-EDU-2026-EUED", "ERASMUS-EDU-2027-PEX-TEACH-ACA",
           "ERASMUS-EDU-2027-PEX-COVE-TOP1", "ERASMUS-EDU-2027-CB-VET-WB", "ERASMUS-EDU-2027-VIRT-EXCH-NE"]
    res = [make(ident=i, title=["Some action"]) for i in ids]
    rem = make(ident="CERV-2026-CITIZENS-REM-GENCRIME-1", title=["Strengthening the remembrance of Roma victims"])
    other = make(ident="ERASMUS-YOUTH-2027-YOUTH-TOG", title=["European Youth Together 2027"])
    out = eu_portal.filter_results(res + [rem, other], TODAY)
    assert [c["id"] for c in out.open_calls] == ["ERASMUS-YOUTH-2027-YOUTH-TOG"]
    assert out.removed["for universities, schools or training providers"] == len(ids)
    assert out.removed["remembrance (history and memory projects)"] == 1
    assert len(eu_portal.filter_results(res + [rem, other], TODAY, education_providers=True).open_calls) == len(ids) + 1
    assert len(eu_portal.filter_results(res + [rem, other], TODAY, remembrance=True).open_calls) == 2


def test_the_profile_decides_who_sees_education_and_remembrance_actions():
    app = eu_portal
    assert not app.is_education_provider({"name": "Associació Camins Oberts", "legal_form": "association"})
    assert app.is_education_provider({"name": "Universitat Popular", "legal_form": "association"})
    assert app.is_education_provider({"name": "Escola Nova", "legal_form": "association"})
    assert not app.works_on_remembrance({"mission": "Inclusive leisure for young people with disabilities", "focus_areas": ["discapacidad"]})
    assert app.works_on_remembrance({"mission": "We keep the memory of the civil war alive", "focus_areas": []})
    assert app.works_on_remembrance({"mission": "x", "focus_areas": ["historia"]})


def test_generic_eu_keywords_are_dropped_and_at_most_five_are_kept():
    data = {"bdns_es": ["discapacidad"], "eu": ["education", "children", "young people", "families", "disability inclusion",
                                              "inclusive sport", "peer mentoring", "a one", "a two", "a three", "a four"]}
    s = kw.validate(json.dumps(data), "Org")
    assert s.eu == ["disability inclusion", "inclusive sport", "peer mentoring", "a one", "a two"]
    assert [w for w, why in s.dropped if why == "too generic for the EU search"] == ["education", "children", "young people", "families"]


def test_regional_variants_of_one_call_become_one_line():
    calls = [eu_result("ERASMUS-EDU-2027-CBHE-REGION-1", "Capacity Building in Higher Education: Western Balkans"),
             eu_result("ERASMUS-EDU-2027-CBHE-REGION-5a", "Capacity Building in Higher Education: Asia"),
             eu_result("ERASMUS-EDU-2027-CBHE-CROSS-REGIONAL", "Capacity Building in Higher Education: Cross-Regional"),
             eu_result("ERASMUS-EDU-2027-CB-VET-WB", "Capacity building in VET in Western Balkans"),
             eu_result("ERASMUS-EDU-2027-CB-VET-SMC", "Capacity building in VET in South Mediterranean Countries"),
             eu_result("ERASMUS-YOUTH-2027-CB-SSA", "Capacity Building in the field of Youth in Sub-Saharan Africa"),
             eu_result("ERASMUS-YOUTH-2027-CB-WB", "Capacity Building in the field of Youth in Western Balkans"),
             eu_result("ERASMUS-EDU-2027-VIRT-EXCH-NE", "Erasmus+ Virtual Exchanges in Neighborhood East"),
             eu_result("ERASMUS-EDU-2027-VIRT-EXCH-SSA", "Erasmus+ Virtual Exchanges in Sub-Saharan Africa"),
             eu_result("ERASMUS-YOUTH-2027-YOUTH-TOG", "European Youth Together 2027"),
             eu_result("EU4H-2027-SANTE-01-PJ-01", "Call for proposals to support action for addressing health inequalities"),
             eu_result("EU4H-2027-SANTE-01-PJ-02", "Call for proposals to address the broader impacts of social media")]
    out = eu_portal.merge_regional_variants(calls)
    assert [c["id"] for c in out] == ["ERASMUS-EDU-2027-CBHE-REGION-1", "ERASMUS-EDU-2027-CB-VET-WB", "ERASMUS-YOUTH-2027-CB-SSA",
                                      "ERASMUS-EDU-2027-VIRT-EXCH-NE", "ERASMUS-YOUTH-2027-YOUTH-TOG",
                                      "EU4H-2027-SANTE-01-PJ-01", "EU4H-2027-SANTE-01-PJ-02"]     # different subjects are not merged
    assert out[0]["variants"] == ["Western Balkans", "Asia", "Cross-Regional"]
    assert out[1]["variants"] == ["Western Balkans", "South Mediterranean Countries"]
    assert out[3]["variants"] == ["Neighborhood East", "Sub-Saharan Africa"] and "variants" not in out[4]
