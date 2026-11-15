"""Online (deployed) mode: settings from the environment or Streamlit secrets, the password check, the spend limits.

Online mode is ON when the APP_PASSWORD secret exists (or GRANT_APP_ONLINE=1; then a missing password makes the app
refuse to start, it never opens unprotected). Locally, with no secrets, none of this applies.
Secrets live only in Streamlit secrets / environment variables, never in the repo.
"""
from __future__ import annotations

import hmac
import os

import cost_log
from i18n import t

MAX_ATTEMPTS = 5                 # wrong passwords per session
DEFAULT_TOTAL_USD = 2.0
DEFAULT_SESSION_USD = 0.5
BRIDGED = ("ANTHROPIC_API_KEY", "AI_MODEL")   # read by libraries from the environment


def _streamlit_secrets():
    try:
        import streamlit as st
        return st.secrets
    except Exception:  # noqa: BLE001 - no secrets file / not running in Streamlit
        return {}


def setting(name: str, secrets=None) -> str | None:
    """Environment variable first, then Streamlit secrets. Empty values count as unset."""
    v = os.environ.get(name)
    if v and v.strip():
        return v.strip()
    try:
        s = secrets if secrets is not None else _streamlit_secrets()
        v = s.get(name)
    except Exception:  # noqa: BLE001
        v = None
    return str(v).strip() if v is not None and str(v).strip() else None


def load_secrets_into_env(secrets=None) -> None:
    """Make sure the API key and the model override reach the libraries even if the host only has them as secrets."""
    for name in BRIDGED:
        if not os.environ.get(name):
            v = setting(name, secrets)
            if v:
                os.environ[name] = v


def is_online(secrets=None) -> bool:
    return bool(setting("APP_PASSWORD", secrets)) or (setting("GRANT_APP_ONLINE", secrets) or "").lower() in ("1", "true", "yes")


def check_password(attempt: str, expected: str | None) -> bool:
    if not expected or not attempt:
        return False
    return hmac.compare_digest(attempt.encode("utf-8"), expected.encode("utf-8"))


def _number(value, default: float) -> float:
    try:
        n = float(value)
    except (TypeError, ValueError):
        return default
    return n if n >= 0 and n == n else default


def make_budget(secrets=None) -> cost_log.Budget:
    """One per visitor session. Limits come from the MAX_TOTAL_USD / MAX_SESSION_USD secrets (defaults $2 / $0.50)."""
    return cost_log.Budget(total_limit=_number(setting("MAX_TOTAL_USD", secrets), DEFAULT_TOTAL_USD),
                           session_limit=_number(setting("MAX_SESSION_USD", secrets), DEFAULT_SESSION_USD))


def budget_line(budget: cost_log.Budget | None) -> str | None:
    if budget is None:
        return None
    return t("Spending limits: this session ${session} of ${session_limit}; whole app ${total} of ${total_limit}.",
             session=f"{budget.session_spent:.3f}", session_limit=f"{budget.session_limit:.2f}",
             total=f"{cost_log.total_spent():.3f}", total_limit=f"{budget.total_limit:.2f}")
