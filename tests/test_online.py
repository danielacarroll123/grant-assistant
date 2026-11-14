"""online.py: settings, password check, budget from settings. No Streamlit needed."""
import os

import pytest

import cost_log
import online


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    for n in ("APP_PASSWORD", "GRANT_APP_ONLINE", "MAX_TOTAL_USD", "MAX_SESSION_USD", "AI_MODEL", "ANTHROPIC_API_KEY"):
        monkeypatch.delenv(n, raising=False)


def test_environment_wins_over_secrets_and_empty_counts_as_unset(monkeypatch):
    secrets = {"MAX_TOTAL_USD": "5", "APP_PASSWORD": "  "}
    assert online.setting("MAX_TOTAL_USD", secrets) == "5"
    monkeypatch.setenv("MAX_TOTAL_USD", "3")
    assert online.setting("MAX_TOTAL_USD", secrets) == "3"
    assert online.setting("APP_PASSWORD", secrets) is None and online.setting("NOPE", secrets) is None


def test_a_broken_secrets_object_does_not_crash():
    class Broken:
        def get(self, name):
            raise RuntimeError("no secrets file")
    assert online.setting("APP_PASSWORD", Broken()) is None


def test_load_secrets_into_env_bridges_key_and_model_only(monkeypatch):
    for n in ("ANTHROPIC_API_KEY", "AI_MODEL", "APP_PASSWORD"):
        monkeypatch.setenv(n, "")                       # registers the variable so it is restored after the test
    online.load_secrets_into_env({"ANTHROPIC_API_KEY": "k-123", "AI_MODEL": "claude-sonnet-5-5", "APP_PASSWORD": "pw"})
    assert os.environ["ANTHROPIC_API_KEY"] == "k-123" and os.environ["AI_MODEL"] == "claude-sonnet-5-5"
    assert os.environ["APP_PASSWORD"] == ""                      # the password is never copied around
    monkeypatch.setenv("ANTHROPIC_API_KEY", "already")
    online.load_secrets_into_env({"ANTHROPIC_API_KEY": "other"})
    assert os.environ["ANTHROPIC_API_KEY"] == "already"


def test_is_online_follows_the_password_secret_or_the_flag(monkeypatch):
    assert online.is_online({}) is False
    assert online.is_online({"APP_PASSWORD": "pw"}) is True
    assert online.is_online({"GRANT_APP_ONLINE": "1"}) is True
    assert online.is_online({"GRANT_APP_ONLINE": "no"}) is False


def test_check_password():
    assert online.check_password("pw", "pw")
    assert not online.check_password("PW", "pw") and not online.check_password("", "pw")
    assert not online.check_password("pw", None) and not online.check_password("", "")
    assert online.check_password("contraseña-ñ", "contraseña-ñ")


def test_budget_defaults_overrides_and_bad_values():
    b = online.make_budget({})
    assert (b.total_limit, b.session_limit) == (2.0, 0.5)
    b = online.make_budget({"MAX_TOTAL_USD": "10", "MAX_SESSION_USD": 1.5})
    assert (b.total_limit, b.session_limit) == (10.0, 1.5)
    b = online.make_budget({"MAX_TOTAL_USD": "lots", "MAX_SESSION_USD": "-1"})
    assert (b.total_limit, b.session_limit) == (2.0, 0.5)         # unusable values fall back to the safe defaults
    assert online.make_budget({"MAX_SESSION_USD": "0"}).session_limit == 0.0   # zero is allowed: blocks all AI use


def test_budget_line(tmp_path):
    assert online.budget_line(None) is None
    b = cost_log.Budget(total_limit=2.0, session_limit=0.5, session_spent=0.0123, log_path=tmp_path / "l.jsonl")
    line = online.budget_line(b)
    assert "$0.012 of $0.50" in line and "of $2.00" in line
