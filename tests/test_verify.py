"""[VERIFY] marking and the unknown-names check (pure code)."""
import guardrails as gr

P = {"mission": "We support young people with disabilities.", "region": "CATALUÑA", "annual_budget": 90000,
     "staff": 3, "volunteers": 25, "beneficiaries": "Children (6-25) in the Vallès Oriental area.",
     "focus_areas": ["discapacidad"], "project_idea": "A two-year programme for 60 young people."}


def mark(t):
    return gr.mark_verify(t, P)


def test_invented_figures_dates_amounts_percentages_are_marked():
    out, n = mark("We reached 500 families in 2019, raising €1,200,000 and a 35% rise by 3 de marzo de 2027.")
    assert n == 5
    for tok in ("500 [VERIFY]", "2019 [VERIFY]", "€1,200,000 [VERIFY]", "35% [VERIFY]"):
        assert tok in out
    assert out.count("[VERIFY]") == 5


def test_profile_figures_pass_in_any_format():
    out, n = mark("We have 3 staff, 25 volunteers, a budget of 90.000 € (or 90,000 euros) and serve 60 young people over two years.")
    assert n == 0 and "[VERIFY]" not in out


def test_number_words_are_marked_unless_in_profile():
    out, n = mark("We run cinco talleres and four workshops, plus twenty sessions.")
    assert n == 3 and "cinco [VERIFY]" in out and "four [VERIFY]" in out and "twenty [VERIFY]" in out
    assert mark("A two-year plan, dos años.")[1] == 0   # 2 is in the profile text ('two-year')


def test_known_limit_value_matching_lets_a_coincidence_through():
    # The NGO has 3 staff, so any '3' passes. Documented limit of matching by value.
    assert mark("We run 3 workshops.")[1] == 0


def test_simple_timeline_positions_are_exempt_but_real_dates_are_not():
    t = "Month 3: start. Months 4-6: run. Q2: review. Phase 1: set up. Year 1: pilot. Mes 3 a 6. Deadline 15/03/2027."
    out, n = mark(t)
    assert n == 1 and "15/03/2027 [VERIFY]" in out


def test_year_as_a_number_is_marked_but_year_position_is_not():
    assert mark("Year 2 of the plan")[1] == 0
    assert mark("In the year 2025 we won")[1] == 1


def test_list_numbering_is_not_a_figure():
    out, n = mark("1. First activity\n2) Second activity\n- Third")
    assert n == 0


def test_idempotent_and_does_not_double_mark_ai_markers():
    once, n1 = mark("We reached 500 families.")
    twice, n2 = mark(once)
    assert once == twice and n2 == 0
    pre, n = mark("We reached 500 [VERIFY] families.")
    assert pre.count("[VERIFY]") == 1 and n == 0


def test_count_unmarked_never_edits():
    t = "We reached 500 families."
    assert gr.count_unmarked(t, P) == 1 and gr.count_unmarked(gr.mark_verify(t, P)[0], P) == 0


def test_decimals_and_thousands_separators():
    assert mark("About 70.000 people and 12,5% growth")[1] == 2


# ---- names -----------------------------------------------------------------------------

KNOWN = "Associació Camins Oberts Vallès Oriental Cataluña CERV programme Ayuntamiento de Granollers"


def test_unknown_names_are_listed_known_ones_are_not():
    text = ("We will work with Fundació Esperança and the Red Cross. The programme runs in Vallès Oriental, "
            "with Ayuntamiento de Granollers. Activities start in March in Spain.")
    names = gr.unknown_names(text, KNOWN)
    assert any("Esperança" in n for n in names) and any("Red Cross" in n for n in names)
    assert not any("Granollers" in n or "Vallès" in n or "Spain" in n or "March" in n for n in names)


def test_sentence_start_word_is_not_a_name():
    assert gr.unknown_names("Objectives are clear. Activities follow.\n- Inclusion first", KNOWN) == []


def test_names_are_capped():
    text = " and ".join(f"Partner Alpha{i}x Beta{i}y" for i in range(30))
    assert len(gr.unknown_names(text, KNOWN)) <= 12


def test_timeline_position_words_and_bullets_are_not_names():
    text = "Mes 1-3: preparar.\n- Pendent de definir\n- Col·laboració con escuelas"
    assert gr.unknown_names(text, KNOWN) == []


def test_strip_urls_keeps_paragraphs_and_bullets():
    out = gr.strip_urls("- One  point\n- Two points\n\n\n\nNext   paragraph https://x.y")
    assert out == "- One point\n- Two points\n\nNext paragraph [link removed]"


def test_guess_language():
    es = "Las familias y los jóvenes con discapacidad participan en las actividades para su inclusión y también con las escuelas."
    ca = "Les famílies i els joves amb discapacitat participen en les activitats per a la seva inclusió i també amb les escoles dels barris."
    en = "The families and the young people with disabilities take part in the activities and the schools will work with their teams."
    assert gr.guess_language(es) == "es" and gr.guess_language(ca) == "ca" and gr.guess_language(en) == "en"
    assert gr.guess_language("Short text") is None


# ---- closing soon (Step E) ---------------------------------------------------------------------

from datetime import date, timedelta


def _call(days, today=date(2026, 11, 14)):
    return {"end_date": (today + timedelta(days=days)).isoformat()}


def test_closing_note_texts_and_the_soon_warning():
    t = date(2026, 11, 14)
    assert gr.closing_note(_call(0), t) == ("Closes today: probably too soon to prepare a good application.", True)
    assert gr.closing_note(_call(1), t)[0].startswith("Closes tomorrow") and gr.closing_note(_call(1), t)[1]
    assert gr.closing_note(_call(9), t) == ("Closes in 9 days: probably too soon to prepare a good application.", True)
    assert gr.closing_note(_call(10), t) == ("Closes in 10 days.", False)
    assert gr.closing_note(_call(120), t) == ("Closes in 120 days.", False)


def test_closing_note_is_none_without_a_valid_or_future_deadline():
    t = date(2026, 11, 14)
    assert gr.closing_note({"end_date": None}, t) is None and gr.closing_note(_call(-1), t) is None
    assert gr.closing_note({}, t) is None


def test_closing_note_for_eu_calls_uses_the_next_deadline():
    t = date(2026, 11, 14)
    eu_call = {"deadlines": ["2026-11-20", "2027-03-01"], "next_deadline": "2026-11-20"}
    assert gr.closing_note(eu_call, t) == ("Closes in 6 days: probably too soon to prepare a good application.", True)
