"""Tests for profile_store.py (validation, save/load in a temp folder) and the committed example profile."""
import json
from datetime import date

import pytest

import funding_gap as fg
import profile_store as ps


def test_example_profile_is_valid_fictional_and_gives_a_gap():
    p = ps.load_profile(ps.EXAMPLE_SLUG)
    assert "fictional" in p["name"].lower() and p["region"] == "CATALUÑA"
    assert p["focus_areas"] and p["funding"] and p["annual_budget"] > 0
    r = fg.compute_gap(p["annual_budget"], p["funding"], date(2026, 11, 12), p["lead_months"])
    assert r.gap > 0 and r.apply_by is not None   # the demo shows a date, not just a warning


def test_slugify_is_safe_for_file_names():
    assert ps.slugify("Associació Camins Oberts!") == "associacio_camins_oberts"
    assert ps.slugify("../../etc/passwd") == "etc_passwd"
    with pytest.raises(ps.ProfileError):
        ps.slugify("***")
    with pytest.raises(ps.ProfileError):
        ps.slugify("")


def test_normalise_fills_defaults_and_cleans_lists():
    p = ps.normalise({"name": " X ", "focus_areas": "a, b ,, A", "legal_form": "Foundation"})
    assert p["name"] == "X" and p["focus_areas"] == ["a", "b"] and p["legal_form"] == "foundation"
    assert p["staff"] == 0 and p["annual_budget"] == 0 and p["lead_months"] == 6 and p["funding"] == []
    assert ps.normalise({"legal_form": "cooperative"})["legal_form"] == "other"


@pytest.mark.parametrize("bad", [
    {"staff": -1}, {"staff": 2.5}, {"volunteers": "many"}, {"annual_budget": -5}, {"annual_budget": "lots"},
    {"annual_budget": float("nan")}, {"lead_months": 99}, {"lead_months": "6"}, {"funding": "none"},
    {"funding": [{"name": "x", "amount": -1, "end": "2027-01-01"}]},
])
def test_normalise_rejects_wrong_data_with_clear_error(bad):
    with pytest.raises(ps.ProfileError):
        ps.normalise(bad)
    with pytest.raises(ps.ProfileError):
        ps.normalise("not a dict")


def test_save_and_load_roundtrip(tmp_path):
    p = {"name": "Test NGO", "annual_budget": 50000, "focus_areas": ["infancia"],
         "funding": [{"name": "G", "amount": 1000, "start": None, "end": date(2027, 5, 1)}]}
    path = ps.save_profile(p, directory=tmp_path)
    assert path.name == "test_ngo.json"
    back = ps.load_profile("test_ngo", directory=tmp_path)
    assert back["annual_budget"] == 50000 and back["funding"][0]["end"] == "2027-05-01"
    assert ps.list_profiles(tmp_path) == ["test_ngo"]
    assert not list(tmp_path.glob("*.tmp"))


def test_example_cannot_be_overwritten(tmp_path):
    with pytest.raises(ps.ProfileError):
        ps.save_profile({"name": "x"}, name=ps.EXAMPLE_SLUG, directory=tmp_path)
    assert not list(tmp_path.glob("*"))


def test_load_rejects_path_tricks_missing_and_damaged_files(tmp_path):
    for bad in ["../secret", "a/b", "", "UPPER", "x.json"]:
        with pytest.raises(ps.ProfileError):
            ps.load_profile(bad, directory=tmp_path)
    with pytest.raises(ps.ProfileError, match="not found"):
        ps.load_profile("nothing", directory=tmp_path)
    (tmp_path / "broken.json").write_text("{not json")
    with pytest.raises(ps.ProfileError, match="damaged"):
        ps.load_profile("broken", directory=tmp_path)
    (tmp_path / "wrong.json").write_text(json.dumps({"annual_budget": -1}))
    with pytest.raises(ps.ProfileError):
        ps.load_profile("wrong", directory=tmp_path)


def test_list_profiles_on_missing_folder_is_empty(tmp_path):
    assert ps.list_profiles(tmp_path / "nope") == []


def test_only_focus_areas_become_search_keywords():
    p = ps.normalise({"name": "Secret Name", "annual_budget": 123456, "mission": "private text",
                      "focus_areas": ["discapacidad", "infancia"]})
    kw = ps.focus_keywords(p)
    assert kw == "discapacidad, infancia"
    for private in ("Secret Name", "123456", "private text"):
        assert private not in kw


# ---- online: download / upload instead of saving on the server -----------------------------------

def test_dumps_loads_round_trip_with_the_example():
    p = ps.load_profile(ps.EXAMPLE_SLUG)
    again = ps.loads(ps.dumps(p).encode("utf-8"))
    assert again == ps.normalise(p) and again["funding"] == p["funding"]


def test_loads_accepts_text_and_unicode():
    p = ps.normalise({"name": "Associació Ñandú", "mission": "Missió", "annual_budget": 1000})
    assert ps.loads(ps.dumps(p))["name"] == "Associació Ñandú"


@pytest.mark.parametrize("data,msg", [
    (b"not json", "not readable JSON"), (b"[1, 2]", "JSON object"), (b"\xff\xfe\x00", "not readable JSON"),
    (b"", "not readable JSON"), (b"x" * (ps.MAX_UPLOAD_BYTES + 1), "too big"),
    (b'{"annual_budget": "lots"}', ".")])
def test_loads_rejects_bad_files_with_a_readable_message(data, msg):
    with pytest.raises(ps.ProfileError, match=msg):
        ps.loads(data)


def test_saving_on_the_server_is_refused_online_but_an_explicit_folder_still_works(tmp_path, monkeypatch):
    p = ps.normalise({"name": "Test Org", "mission": "m", "annual_budget": 10})
    monkeypatch.setenv("GRANT_APP_ONLINE", "1")
    with pytest.raises(ps.ProfileError, match="not saved on the server"):
        ps.save_profile(p)
    assert ps.save_profile(p, directory=tmp_path).exists()
    monkeypatch.delenv("GRANT_APP_ONLINE")
    monkeypatch.setenv("APP_PASSWORD", "x")
    with pytest.raises(ps.ProfileError, match="not saved on the server"):
        ps.save_profile(p)


# ------------------------------------------------------------------ Step F5: funding needs


def test_old_profile_without_the_needs_section_loads_with_defaults():
    p = ps.normalise({"name": "x", "mission": "m"})
    assert p["funding_needs"] == ps.DEFAULT_NEEDS and ps.needs_are_default(p["funding_needs"])
    old = ps.loads(json.dumps({k: v for k, v in ps.empty_profile().items() if k != "funding_needs"}))
    assert old["funding_needs"] == ps.DEFAULT_NEEDS


def test_the_example_profile_still_loads():
    assert ps.load_profile(ps.EXAMPLE_SLUG)["funding_needs"] == ps.DEFAULT_NEEDS


def test_needs_roundtrip_and_validation():
    needs = {"uses": ["training", "staff", "bogus"], "amount": 40000, "project_budget": 50000, "cofunding_amount": 10000,
             "partners": "no", "note": "  two years,  school  partners "}
    p = ps.normalise({"funding_needs": needs})
    assert p["funding_needs"] == {"uses": ["staff", "training"], "amount": 40000.0, "need_by": None, "project_budget": 50000.0,
                                  "cofunding_amount": 10000.0, "partners": "no", "note": "two years, school partners"}
    assert ps.loads(ps.dumps(p))["funding_needs"] == p["funding_needs"]
    assert not ps.needs_are_default(p["funding_needs"])


def test_unknown_choices_fall_back_to_the_default_and_amount_zero_means_not_set():
    n = ps.normalise_needs({"uses": ["lottery"], "partners": "", "amount": 0, "project_budget": 0, "note": "x" * 999})
    assert n["uses"] == [] and n["partners"] == "maybe" and n["amount"] is None and n["project_budget"] is None
    assert len(n["note"]) == ps.NOTE_LIMIT
    assert ps.normalise_needs("garbage") == ps.DEFAULT_NEEDS and ps.normalise_needs(None) == ps.DEFAULT_NEEDS


@pytest.mark.parametrize("bad", [-1, "lots", True])
def test_bad_amounts_are_a_readable_error(bad):
    with pytest.raises(ps.ProfileError, match="amount you are looking for"):
        ps.normalise_needs({"amount": bad})
