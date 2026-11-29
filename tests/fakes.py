"""A fake Anthropic client: tests never call the real API."""
import json
from types import SimpleNamespace


def make_response(text, input_tokens=5000, output_tokens=1000, stop_reason="end_turn"):
    return SimpleNamespace(
        content=[SimpleNamespace(type="text", text=text)],
        usage=SimpleNamespace(input_tokens=input_tokens, output_tokens=output_tokens,
                              cache_read_input_tokens=0, cache_creation_input_tokens=0),
        stop_reason=stop_reason,
    )


def ranking_json(ids, score=lambda i: 50, **over):
    rows = []
    for n, cid in enumerate(ids):
        s = score(n)
        row = {"id": cid, "fit_score": s, "relevance": "high" if s >= 65 else "medium" if s >= 40 else "low",
               "thematic_link": "Same subject as the mission.", "reason": "Fits the mission.", "eligibility": "eligible", "blocking_requirement": "",
               "next_step": "Read the call rules.", "missing_requirements": [], "questions": [],
               "cofunding_needed": "no", "cofunding_note": "", "consortium_needed": "no",
               "grant_size_vs_budget": "fits", "size_note": ""}
        row.update(over)
        rows.append(row)
    return json.dumps({"rankings": rows})


class FakeClient:
    """messages.create returns the queued replies (or a callable's result) and records every request."""

    def __init__(self, reply=None):
        self.requests = []
        self._reply = reply
        self.messages = SimpleNamespace(create=self._create)

    @property
    def n_calls(self):
        return len(self.requests)

    def _create(self, **kw):
        self.requests.append(kw)
        r = self._reply(kw) if callable(self._reply) else self._reply
        if isinstance(r, Exception):
            raise r
        return r

    def last_user_text(self):
        return self.requests[-1]["messages"][0]["content"]


def ids_in_request(kw):
    """The call ids the model was asked to rank (parsed from the prompt)."""
    import re
    return re.findall(r'<call id="(c\d+)">', kw["messages"][0]["content"])
