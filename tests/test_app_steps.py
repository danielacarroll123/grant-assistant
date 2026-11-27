"""Step flow: timeline at the top, Next / Back buttons, the step kept across a language switch, links from the checklist."""
from streamlit.testing.v1 import AppTest

from tests.test_app_rank import APP, env, start  # noqa: F401


def test_timeline_and_first_step(env):
    at = AppTest.from_file(APP, default_timeout=60).run()
    assert not at.exception and at.session_state["step_tab"] == "1 · Profile"
    line = next(m.value for m in at.markdown if "2 · Funding needs" in m.value and "›" in m.value)
    assert line.startswith("🔵 **1 · Profile**") and "⚪ 5 · Draft" in line
    assert not any(b.label == "‹ Back" and b.key == "back_0" for b in at.button)        # no Back on the first step


def test_next_and_back_move_one_step_each(env):
    at = start()
    for i, expected in enumerate(("2 · Funding needs", "3 · Search", "4 · Rank", "5 · Draft")):
        next(b for b in at.button if b.key == f"next_{i}").click().run()
        assert at.session_state["step_tab"] == expected and not at.exception
    assert not any(b.label == "Next ›" and b.key == "next_4" for b in at.button)       # no Next after the last step
    next(b for b in at.button if b.key == "back_4").click().run()
    assert at.session_state["step_tab"] == "4 · Rank"


def test_timeline_marks_done_steps(env):
    at = start()
    line = next(m.value for m in at.markdown if "›" in m.value and "Funding needs" in m.value)
    assert line.startswith("🔵 **1 · Profile**")
    next(b for b in at.button if b.key == "next_0").click().run()
    line = next(m.value for m in at.markdown if "›" in m.value and "Funding needs" in m.value)
    assert line.startswith("✅ 1 · Profile  ›  🔵 **2 · Funding needs**")


def test_step_survives_a_language_switch(env):
    at = AppTest.from_file(APP, default_timeout=60).run()
    next(b for b in at.button if b.key == "next_0").click().run()
    assert at.session_state["step_idx"] == 1                      # the step the visitor is on, remembered by number
    # A new run with the other language (the widget helper of AppTest cannot re-read translated option labels, so the
    # state a browser would hold is set directly): the stored English label is no longer a tab, the number is used.
    at2 = AppTest.from_file(APP, default_timeout=60)
    at2.session_state["ui_lang"], at2.session_state["step_tab"], at2.session_state["step_idx"] = "es", "2 · Funding needs", 1
    at2.run()
    assert not at2.exception and at2.session_state["step_tab"] == "2 · Necesidades de financiación"


def test_checklist_has_buttons_back_to_the_steps_without_javascript(env):
    at = AppTest.from_file(APP, default_timeout=60).run()
    btn = next(b for b in at.button if b.key == "goto_needs_search")
    next(b for b in at.button if b.key == "next_0").click().run()
    assert at.session_state["step_tab"] == "2 · Funding needs"
    next(b for b in at.button if b.key == "goto_profile_search").click().run()
    assert at.session_state["step_tab"] == "1 · Profile" and btn is not None
    assert "window.parent" not in open(APP, encoding="utf-8").read()
