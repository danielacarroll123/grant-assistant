"""Online mode in the app (Streamlit AppTest): password gate, fail-closed, spending limits."""
import pytest
from streamlit.testing.v1 import AppTest

import profile_store as ps
from tests.test_app_draft import denv, tmp_draft_cache  # noqa: F401
from tests.test_app_rank import APP, env, rank_button  # noqa: F401
from tests.test_app_draft import draft_calls

PW = "test-password"


@pytest.fixture
def online_env(denv, monkeypatch):
    monkeypatch.setenv("APP_PASSWORD", PW)
    monkeypatch.setattr("time.sleep", lambda s: None)
    for n in ("MAX_TOTAL_USD", "MAX_SESSION_USD"):
        monkeypatch.delenv(n, raising=False)
    return denv


def gate():
    return AppTest.from_file(APP, default_timeout=60).run()


def login(at, pw=PW):
    at.text_input[0].set_value(pw)
    at.button[0].click().run()
    return at


def test_local_mode_has_no_gate(denv):
    at = gate()
    assert not at.exception and len(at.tabs) == 5 and not any(t.type == "password" for t in at.text_input)


def test_online_shows_only_the_password_screen(online_env):
    at = gate()
    assert not at.exception and len(at.tabs) == 0
    assert at.text_input[0].label == "Password" and at.text_input[0].proto.type == 1      # 1 = masked password field
    assert any("Prototype for testing" in c.value for c in at.caption)


def test_wrong_password_stays_closed_and_correct_one_opens(online_env):
    at = login(gate(), "nope")
    assert any("Wrong password" in e.value for e in at.error) and len(at.tabs) == 0
    at = login(at)
    assert not at.exception and len(at.tabs) == 5


def test_too_many_wrong_passwords_lock_the_session(online_env):
    at = gate()
    for _ in range(5):
        login(at, "bad")
    at.run()
    assert any("Too many wrong passwords" in e.value for e in at.error)
    assert len(at.text_input) == 0


def test_online_flag_without_a_password_fails_closed(denv, monkeypatch):
    monkeypatch.setenv("GRANT_APP_ONLINE", "1")
    monkeypatch.delenv("APP_PASSWORD", raising=False)
    at = gate()
    assert not at.exception and len(at.tabs) == 0
    assert any("no password is configured" in e.value for e in at.error)


def test_password_is_never_shown_on_the_page(online_env):
    at = login(gate())
    page = " ".join([m.value for m in at.markdown] + [c.value for c in at.caption] + [i.value for i in at.info])
    assert PW not in page


def start_online(at):
    at.selectbox(key="profile_to_load").select(ps.EXAMPLE_SLUG).run()
    next(b for b in at.button if b.label == "Load").click().run()
    return at


def test_session_limit_blocks_rank_before_any_api_call(online_env, monkeypatch):
    monkeypatch.setenv("MAX_SESSION_USD", "0")
    from tests.test_ranking import bdns as make_call
    from sources import bdns
    at = login(gate())
    start_online(at)
    at.session_state["result"] = (bdns.SearchResult(open_calls=[make_call(1, type="Concurrencia competitiva")], searched=1), ["x"], ["CATALUÑA"])
    at.run()
    rank_button(at).click().run()
    assert not at.exception and online_env.n_calls == 0
    assert any("session's AI spending limit" in e.value for e in at.error)


def test_budget_line_is_shown_online_and_a_paid_run_counts(online_env):
    from tests.test_ranking import bdns as make_call
    from sources import bdns
    at = login(gate())
    start_online(at)
    at.session_state["result"] = (bdns.SearchResult(open_calls=[make_call(1, type="Concurrencia competitiva")], searched=1), ["x"], ["CATALUÑA"])
    at.run()
    assert not any("Spending limits" in c.value for c in at.caption)        # hidden online too, unless Developer view
    at.checkbox(key="dev_view").check().run()
    assert any("Spending limits: this session $0.000 of $0.50" in c.value for c in at.caption)
    rank_button(at).click().run()
    assert online_env.n_calls == 1
    assert any("Spending limits:" in c.value and "$0.000 of $0.50" not in c.value for c in at.caption)


# ---- profiles and caches online --------------------------------------------------------------------

def test_online_profile_tab_has_no_server_save_and_nothing_is_written(online_env, monkeypatch, tmp_path):
    monkeypatch.setattr(ps, "PROFILE_DIR", tmp_path / "profiles")
    real = ps.PROFILE_DIR
    example = ps.EXAMPLE_SLUG
    (real).mkdir(); (real / f"{example}.json").write_text(
        (ps.Path(__file__).resolve().parent.parent / "data" / "profiles" / f"{example}.json").read_text())
    at = login(gate())
    assert not any(b.label == "Save profile" for b in at.button) and not any(t.label == "Save as" for t in at.text_input)
    assert [b.proto.label for b in at.get("download_button") if "profile" in b.proto.label] == ["Download my profile (JSON)"]
    assert sorted(u.key for u in at.get("file_uploader")) == ["profile_doc", "profile_upload"]
    sel = next(s for s in at.selectbox if s.key == "profile_to_load")
    assert len(sel.options) == 1 and sel.options[0].startswith(example)   # only the committed example, never other testers' files
    start_online(at)
    assert not at.exception
    assert sorted(p.name for p in real.iterdir()) == [f"{example}.json"]
    assert any("Nothing is saved on the server" in c.value for c in at.caption)


def test_local_profile_tab_still_saves_to_disk(denv):
    at = gate()
    assert any(b.label == "Save profile" for b in at.button) and [u.key for u in at.get("file_uploader")] == ["profile_doc"]   # no JSON upload locally, only the document box
    assert any("Saved only on this computer" in c.value for c in at.caption)


def test_online_ai_answers_are_cached_per_session_not_on_the_shared_disk(online_env, tmp_path):
    from tests.test_ranking import bdns as make_call
    from sources import bdns
    import ranking
    at = login(gate())
    start_online(at)
    at.session_state["result"] = (bdns.SearchResult(open_calls=[make_call(1, type="Concurrencia competitiva")], searched=1), ["x"], ["CATALUÑA"])
    at.run()
    rank_button(at).click().run()
    assert online_env.n_calls == 1 and not at.exception
    assert not ranking.CACHE_DIR.exists()                          # the shared cache folder was not used
    rank_button(at).click().run()
    assert online_env.n_calls == 1                                 # but the session still gets its own cache hit


def test_upload_box_limit_matches_what_the_app_accepts(online_env):
    from profile_store import MAX_UPLOAD_BYTES
    at = login(gate())
    up = next(u for u in at.get("file_uploader") if u.proto.id.endswith("profile_upload"))
    assert up.proto.max_upload_size_mb == 1 and MAX_UPLOAD_BYTES == 1024 * 1024
    assert any("max 1 MB" in str(h) for h in [up.proto.help])
