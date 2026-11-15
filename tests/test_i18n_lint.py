"""No hard-coded English in app.py's visible widgets: every text shown goes through t()."""
import ast
import re
from pathlib import Path

APP = Path(__file__).resolve().parent.parent / "app.py"
UI = {"caption", "markdown", "info", "warning", "error", "success", "write", "subheader", "header", "title", "button",
      "text_input", "text_area", "number_input", "selectbox", "checkbox", "expander", "metric", "download_button",
      "file_uploader", "multiselect", "slider", "spinner", "text", "progress", "form_submit_button", "radio"}
ALLOWED = {"🔎 Grant Finder",      # the product name
           "Language / Idioma",    # the switch itself is bilingual
           "BDNS  · "}             # "BDNS <code> · <type from the call>": a name and call data


def _has_words(s: str) -> bool:
    return bool(re.search(r"[A-Za-z]{3,}", re.sub(r"\{[^}]*\}", "", s)))


def _literal_parts(node):
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        yield node.value
    elif isinstance(node, ast.JoinedStr):
        yield "".join(v.value for v in node.values if isinstance(v, ast.Constant))
    elif isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        yield from _literal_parts(node.left)
        yield from _literal_parts(node.right)


def test_app_has_no_untranslated_visible_text():
    tree = ast.parse(APP.read_text(encoding="utf-8"))
    bad = []
    for node in ast.walk(tree):
        if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in UI):
            continue
        if isinstance(node.func.value, ast.Name) and node.func.value.id == "log":
            continue   # the server log stays in English
        candidates = list(node.args[:1]) + [k.value for k in node.keywords if k.arg in ("help", "placeholder", "label", "text")]
        for arg in candidates:
            for s in _literal_parts(arg):
                if s in ALLOWED or not _has_words(s) or re.fullmatch(r"[\W\d_a-z]*", s):   # code-like / lowercase keys
                    continue
                bad.append(f"app.py:{node.lineno}: {s[:70]!r}")
    assert not bad, "hard-coded visible text (wrap it in t()):\n" + "\n".join(bad)
