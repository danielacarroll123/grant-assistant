"""Every t("...") text in the source has a Spanish entry with the same placeholders, and no entry is unused."""
import ast
from pathlib import Path

import i18n
from i18n_es import ES

ROOT = Path(__file__).resolve().parent.parent
SOURCES = [p for p in list(ROOT.glob("*.py")) + list(ROOT.glob("sources/*.py"))
           if p.name not in ("i18n_es.py",) and not p.name.startswith("test_")]


def used_texts() -> dict[str, list[str]]:
    found: dict[str, list[str]] = {}
    for path in SOURCES:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            f = node.func
            name = f.id if isinstance(f, ast.Name) else f.attr if isinstance(f, ast.Attribute) else None
            if name not in ("t", "mark") or not node.args or (isinstance(f, ast.Attribute) and getattr(f.value, "id", "") != "i18n"):
                continue
            arg = node.args[0]
            if isinstance(arg, ast.JoinedStr):
                raise AssertionError(f"{path.name}:{node.lineno}: use t('... {{name}} ...', name=...), not an f-string")
            if not (isinstance(arg, ast.Constant) and isinstance(arg.value, str)):
                assert name == "t", f"{path.name}:{node.lineno}: mark() needs a plain string"
                continue   # t(variable): the variable's text is marked with mark() where it is defined
            found.setdefault(arg.value, []).append(f"{path.name}:{node.lineno}")
    return found


def test_every_text_has_a_spanish_entry():
    missing = {k: v for k, v in used_texts().items() if k not in ES}
    assert not missing, "missing Spanish for:\n" + "\n".join(f"{v[0]}  {k[:80]!r}" for k, v in missing.items())


def test_no_unused_entries():
    unused = [k for k in ES if k not in used_texts()]
    assert not unused, "unused Spanish entries:\n" + "\n".join(k[:80] for k in unused)


def test_placeholders_match():
    bad = [k for k, v in ES.items() if i18n.placeholders(k) != i18n.placeholders(v)]
    assert not bad, "placeholders differ:\n" + "\n".join(k[:80] for k in bad)


def test_spanish_is_not_a_copy_of_the_english_and_not_empty():
    same = [k for k, v in ES.items() if not v.strip() or v == k]
    short_ok = {k for k in same if len(k) <= 12}   # names such as "Costs", "Total" may be equal
    assert not (set(same) - short_ok), "not translated:\n" + "\n".join(sorted(set(same) - short_ok))


def test_english_is_the_default_and_unknown_text_falls_back():
    assert i18n.current() == "en"
    assert i18n.t("Hello {n}", n=3) == "Hello 3"
    assert i18n.t("Hello {n}", lang="es", n=3) == "Hello 3"      # not in the table: English fallback
