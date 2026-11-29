"""Offline tests for sources/bdns.py: saved samples in data/bdns/ plus hand-made edge cases."""
import glob
import json
from datetime import date

import pytest

from sources import bdns

TODAY = date(2026, 11, 12)  # the day the samples were saved; keeps results stable


def load_details():
    return [json.loads(open(f, encoding="utf-8").read()) for f in sorted(glob.glob(str(bdns.SAMPLE_DIR / "detail" / "*.json")))]


def make(**over):
    """A valid open competitive call for non-profits; override fields per test."""
    d = {
        "codigoBDNS": "900001", "descripcion": "Convocatoria de subvenciones a entidades sociales",
        "tipoConvocatoria": "Concurrencia competitiva - canónica",
        "tiposBeneficiarios": [{"descripcion": "PERSONAS JURÍDICAS QUE NO DESARROLLAN ACTIVIDAD ECONÓMICA"}],
        "regiones": [{"descripcion": "ES511 - Barcelona"}],
        "fechaInicioSolicitud": "2026-11-01", "fechaFinSolicitud": "2026-12-31",
        "sedeElectronica": "https://sede.example.es/x", "urlBasesReguladoras": "https://example.es/bases",
        "presupuestoTotal": 1000, "organo": {"nivel3": "AYUNTAMIENTO DE PRUEBA"},
    }
    d.update(over)
    return d


# ---- individual filters --------------------------------------------------------

def test_direct_grant_is_not_competitive():
    assert not bdns.is_competitive(make(tipoConvocatoria="Concesión directa - instrumental"))
    assert bdns.is_competitive(make())


def test_cancelled_detected():
    assert bdns.is_cancelled(make(descripcion="ANULADA Convocatoria de subvenciones"))
    assert not bdns.is_cancelled(make())


def test_nonprofit_beneficiary():
    sme = [{"descripcion": "PYME Y PERSONAS FÍSICAS QUE DESARROLLAN ACTIVIDAD ECONÓMICA"}]
    assert not bdns.is_for_nonprofits(make(tiposBeneficiarios=sme))
    assert not bdns.is_for_nonprofits(make(tiposBeneficiarios=[]))
    assert bdns.is_for_nonprofits(make())


def test_deadline_is_decided_from_date_not_abierto_flag():
    assert bdns.deadline_status(make(fechaFinSolicitud="2026-11-11", abierto=True), TODAY) == "closed"
    assert bdns.deadline_status(make(fechaFinSolicitud="2026-11-12", abierto=False), TODAY) == "open"  # today counts
    assert bdns.deadline_status(make(fechaFinSolicitud=None, abierto=True), TODAY) == "unknown"
    assert bdns.deadline_status(make(fechaFinSolicitud="not a date"), TODAY) == "unknown"


@pytest.mark.parametrize("raw,expected", [
    ("www.navarra.es", "https://www.navarra.es"),
    ("WWW.XUNTA.ES", "https://www.xunta.es"),
    (" https://transparencia.xunta.gal/es/tema ", "https://transparencia.xunta.gal/es/tema"),
    ("Sede electrónica del Ayuntamiento de Crevillent (https://crevillent.sedipualba.es/)", "https://crevillent.sedipualba.es/"),
    ("sede.lasrozas.es", "https://sede.lasrozas.es"),
    ("Sede electrónica del Ayuntamiento", None),
    ("", None), (None, None),
])
def test_clean_url(raw, expected):
    assert bdns.clean_url(raw) == expected


def test_main_link_is_always_the_calls_own_bdns_page():
    for over in ({}, dict(sedeElectronica=None), dict(sedeElectronica=None, urlBasesReguladoras="texto sin enlace")):
        link, source = bdns.best_link(make(**over))
        assert source == "bdns" and link.endswith("/GE/es/convocatorias/900001")
    assert bdns.best_link(make(codigoBDNS=None)) == (None, "none")


def test_region_filter():
    cat = ("ES51",)
    assert bdns.region_ok(make(regiones=[{"descripcion": "ES511 - Barcelona"}]), cat)
    assert bdns.region_ok(make(regiones=[{"descripcion": "ES51 - CATALUÑA"}]), cat)
    assert bdns.region_ok(make(regiones=[{"descripcion": "ES - ESPAÑA "}]), cat)  # national always kept
    assert not bdns.region_ok(make(regiones=[{"descripcion": "ES523 - Valencia / València"}]), cat)
    assert not bdns.region_ok(make(regiones=[]), cat)
    assert bdns.region_ok(make(regiones=[{"descripcion": "ES523 - Valencia"}]), None)  # no region filter


# ---- the filter pipeline on hand-made edge cases -------------------------------

def test_pipeline_edge_cases_land_in_the_right_bucket():
    details = [
        make(codigoBDNS="1"),                                                          # kept
        make(codigoBDNS="2", fechaFinSolicitud=None),                                  # verify
        make(codigoBDNS="3", fechaFinSolicitud="2026-01-01", abierto=True),            # expired
        make(codigoBDNS="4", tipoConvocatoria="Concesión directa - instrumental"),     # direct
        make(codigoBDNS="5", descripcion="ANULADA Convocatoria X"),                    # cancelled
        make(codigoBDNS="6", tiposBeneficiarios=[{"descripcion": "GRAN EMPRESA"}]),    # business only
        make(codigoBDNS="7", regiones=[{"descripcion": "ES523 - Valencia"}]),          # other region
    ]
    r = bdns.filter_details(details, TODAY)
    assert [c["bdns_code"] for c in r.open_calls] == ["1"]
    assert [c["bdns_code"] for c in r.verify_calls] == ["2"]
    assert r.removed == {"deadline passed": 1, "not competitive (direct grant)": 1, "cancelled": 1,
                         "not for non-profits": 1, "other region": 1}


def test_open_calls_sorted_by_soonest_deadline():
    r = bdns.filter_details([make(codigoBDNS="a", fechaFinSolicitud="2026-12-31"),
                             make(codigoBDNS="b", fechaFinSolicitud="2026-11-20")], TODAY)
    assert [c["bdns_code"] for c in r.open_calls] == ["b", "a"]


# ---- saved sample data ---------------------------------------------------------

def test_samples_exist_and_contain_the_known_traps():
    details = load_details()
    assert len(details) >= 100
    assert any(not bdns.is_competitive(d) for d in details)                 # direct grants
    assert any(bdns.deadline_status(d, TODAY) == "unknown" for d in details)  # no end date
    assert any(bdns.deadline_status(d, TODAY) == "closed" for d in details)   # expired
    assert any(bdns.is_cancelled(d) for d in details)                         # ANULADA
    assert any(d.get("abierto") and not bdns.is_competitive(d) for d in details)  # unreliable flag


def test_nothing_unsafe_survives_on_sample_data():
    r = bdns.filter_details(load_details(), TODAY, regions=None)  # all regions: strictest check
    for c in r.open_calls + r.verify_calls:
        assert "ANULADA" not in c["title"].upper()
        assert "competitiva" in c["type"].lower()
        assert c["link"] and c["link"].startswith(("http://", "https://"))
    for c in r.open_calls:
        assert c["end_date"] >= TODAY.isoformat()
    for c in r.verify_calls:
        assert bdns.parse_date(c["end_date"]) is None


def test_sample_result_with_default_regions_is_a_subset():
    everywhere = bdns.filter_details(load_details(), TODAY, regions=None)
    local = bdns.filter_details(load_details(), TODAY)
    codes_all = {c["bdns_code"] for c in everywhere.open_calls + everywhere.verify_calls}
    codes_local = {c["bdns_code"] for c in local.open_calls + local.verify_calls}
    assert codes_local <= codes_all
    assert local.removed["other region"] > 0


def test_offline_find_calls_end_to_end():
    r = bdns.find_calls("discapacidad", since=date(2026, 5, 12), today=TODAY, offline=True)
    assert r.searched == 100
    accounted = len(r.open_calls) + len(r.verify_calls) + sum(r.removed.values())
    assert accounted == 100  # every candidate is either shown or counted as removed


def test_load_regions_offline():
    regions = bdns.load_regions(offline=True)
    cat = [x for x in regions if x["code"] == "ES51"]
    assert cat and isinstance(cat[0]["id"], int)


def test_http_error_becomes_clear_bdns_error(monkeypatch):
    import requests

    def boom(*a, **k):
        raise requests.ConnectionError("down")
    monkeypatch.setattr(bdns.requests, "get", boom)
    with pytest.raises(bdns.BDNSError):
        bdns.search("discapacidad", date(2026, 5, 12))


# ---- multi-keyword, region-only, pages, verify-link ----------------------------

def test_parse_keywords():
    assert bdns.parse_keywords("discapacidad, inclusión ,, Discapacidad") == ["discapacidad", "inclusión"]
    assert bdns.parse_keywords("") == [] and bdns.parse_keywords(None) == []


def fake_search(monkeypatch, rows_by_key, pages_seen=None):
    """Replace bdns.search; rows_by_key maps (keyword, region_id) -> rows. Details come from make()."""
    calls = []

    def _search(keywords, since, beneficiary=2, region_id=None, pages=2, page_size=50, offline=False,
                finalidad=None):
        calls.append((keywords, region_id, pages))
        return rows_by_key[(keywords, region_id)]
    monkeypatch.setattr(bdns, "search", _search)
    monkeypatch.setattr(bdns, "get_detail", lambda n, offline=False: make(codigoBDNS=str(n)))
    return calls


def test_several_keywords_one_search_each_merged_without_duplicates(monkeypatch):
    rows = {("a", None): [{"numeroConvocatoria": 1}, {"numeroConvocatoria": 2}],
            ("b", None): [{"numeroConvocatoria": 2}, {"numeroConvocatoria": 3}]}
    calls = fake_search(monkeypatch, rows)
    r = bdns.find_calls("a, b", since=date(2026, 5, 12), today=TODAY, pages=3, expand=False)
    assert [c[0] for c in calls] == ["a", "b"] and all(c[2] == 3 for c in calls)
    assert r.searched == 3
    assert sorted(c["bdns_code"] for c in r.open_calls) == ["1", "2", "3"]


def test_region_only_search_uses_region_ids(monkeypatch):
    rows = {("", 1): [{"numeroConvocatoria": 1}], ("", 49): [{"numeroConvocatoria": 2}]}
    calls = fake_search(monkeypatch, rows)
    r = bdns.find_calls("", since=date(2026, 5, 12), today=TODAY, region_ids=[1, 49])
    assert [(c[0], c[1]) for c in calls] == [("", 1), ("", 49)]
    assert r.searched == 2


def test_no_keyword_and_no_region_is_a_clear_error():
    with pytest.raises(bdns.BDNSError):
        bdns.find_calls("  ,  ", since=date(2026, 5, 12), today=TODAY)


def test_search_omits_description_when_no_keyword(monkeypatch):
    seen = []

    def fake_get(path, **params):
        seen.append(params)
        return {"content": []}
    monkeypatch.setattr(bdns, "_get", fake_get)
    bdns.search("", date(2026, 5, 12), region_id=49)
    assert "descripcion" not in seen[0] and seen[0]["regiones"] == 49
    bdns.search("infancia", date(2026, 5, 12))
    assert seen[1]["descripcion"] == "infancia"


def test_search_reads_requested_number_of_pages(monkeypatch):
    pages = []

    def fake_get(path, **params):
        pages.append(params["page"])
        return {"content": [{"numeroConvocatoria": params["page"] * 100 + i} for i in range(50)]}
    monkeypatch.setattr(bdns, "_get", fake_get)
    monkeypatch.setattr(bdns, "PAUSE_SECONDS", 0)
    assert len(bdns.search("x", date(2026, 5, 12), pages=4)) == 200
    assert pages == [0, 1, 2, 3]


DIBA_DOCS = [
    {"id": 1555237, "descripcion": "Documento de la convocatoria en lengua cooficial", "nombreFic": "Bases convocatòria Entitats 2027- català.pdf"},
    {"id": 1555236, "descripcion": "Documento de la convocatoria en español", "nombreFic": "Bases convocatoria Entitats 2027 - Castellà.pdf"},
]


def diba(**over):
    """The shape of BDNS 941902 (Diputació de Barcelona): urlBasesReguladoras is the GENERAL ordinance."""
    return make(sedeElectronica=None, codigoBDNS="941902", documentos=DIBA_DOCS, descripcion="CONVOCATORIA Y BASES\n  ESPECÍFICAS DEL AÑO",
                urlBasesReguladoras="https://www.diba.cat/documents/446885/0/Ordenan%C3%A7a+General+Subvencions+17.pdf", **over)


def test_general_ordinance_is_never_offered_as_the_calls_link():
    call = bdns.to_call(diba(), TODAY)
    assert call["link"].endswith("/GE/es/convocatorias/941902")
    urls = [u for _, u in bdns.links_for(call)]
    assert not any("Ordenan" in u or "diba.cat" in u for u in urls)
    assert "link_source" not in call and "verify_link" not in call


def test_call_document_link_is_the_calls_own_pdf_in_the_chosen_language():
    call = bdns.to_call(diba(), TODAY)
    es = bdns.links_for(call, "es")
    assert [l for l, _ in es][0] == "Official BDNS page of this call"
    assert es[1][1] == bdns.document_url(1555236) and "Castellà" in es[1][0]
    assert bdns.links_for(call, "ca")[1][1] == bdns.document_url(1555237)
    assert bdns.links_for(call, "es", label_lang="es")[0][0].startswith("Página oficial")


def test_annexes_only_means_no_document_link_and_sede_is_labelled_extra():
    annex = [{"id": 9, "descripcion": "Anexo II modelo de solicitud", "nombreFic": "anexo.pdf"}]
    call = bdns.to_call(make(documentos=annex), TODAY)
    links = bdns.links_for(call)
    assert [u for _, u in links][0].endswith("/convocatorias/900001") and len(links) == 2   # page + sede, no PDF
    assert links[1][0].startswith("Electronic office") and links[1][1] == "https://sede.example.es/x"
    assert bdns.pick_document(annex, "es") is not None and bdns.pick_document(annex, "es", strict=True) is None


def test_title_is_one_line():
    assert bdns.to_call(diba(), TODAY)["title"] == "CONVOCATORIA Y BASES ESPECÍFICAS DEL AÑO"


# ---- recall: es/ca expansion, generic searches, theme filter -------------------

def test_expand_adds_catalan_spanish_and_generic_queries():
    q = bdns.expand_keywords(["discapacidad", "Infància", "mujeres", "inclusión"])
    for expected in ("discapacidad", "discapacitat", "infancia", "Infància", "mujeres", "dones",
                     "inclusión", "inclusió"):
        assert expected in q
    for g in bdns.GENERIC_QUERIES:
        assert g in q
    assert len({x.lower() for x in q}) == len(q)  # no duplicates


def test_expand_unknown_word_kept_and_accents_ignored():
    q = bdns.expand_keywords(["xyzzy", "INFANCIA"])
    assert "xyzzy" in q and "infància" in q


def test_find_calls_runs_the_expanded_queries(monkeypatch):
    rows = {}
    for k in bdns.expand_keywords(["discapacidad"], generic=False):
        rows[(k, None)] = [{"numeroConvocatoria": 1}]
    calls = fake_search(monkeypatch, rows)
    r = bdns.find_calls("discapacidad", since=date(2026, 5, 12), today=TODAY)
    assert {c[0] for c in calls} == set(r.queries)
    assert "discapacitat" in r.queries and "IRPF" not in r.queries        # batch 5: no generic NGO searches, ever
    assert r.searched == 1


def test_theme_filter_sent_as_finalidad(monkeypatch):
    seen = []
    monkeypatch.setattr(bdns, "_get", lambda path, **p: seen.append(p) or {"content": []})
    bdns.search("x", date(2026, 5, 12), finalidad=5)
    bdns.search("x", date(2026, 5, 12))
    assert seen[0]["finalidad"] == 5 and "finalidad" not in seen[1]


# ---- speed: disk cache and limited parallelism ---------------------------------

@pytest.fixture
def clean_cache(tmp_path, monkeypatch):
    monkeypatch.setattr(bdns, "CACHE_DIR", tmp_path / "cache")
    monkeypatch.setattr(bdns, "MIN_REQUEST_INTERVAL", 0)
    bdns._detail_cache.clear()
    yield tmp_path / "cache"
    bdns._detail_cache.clear()


def test_detail_cached_on_disk_and_reused(clean_cache, monkeypatch):
    n = []
    monkeypatch.setattr(bdns, "_get", lambda path, **p: n.append(1) or {"codigoBDNS": p["numConv"]})
    assert bdns.get_detail("777")["codigoBDNS"] == "777"
    bdns._detail_cache.clear()  # simulate a new session: only the disk is left
    assert bdns.get_detail("777")["codigoBDNS"] == "777"
    assert len(n) == 1 and (clean_cache / "777.json").exists()


def test_expired_or_corrupt_cache_is_refetched(clean_cache, monkeypatch):
    import os
    n = []
    monkeypatch.setattr(bdns, "_get", lambda path, **p: n.append(1) or {"codigoBDNS": p["numConv"]})
    clean_cache.mkdir(parents=True)
    (clean_cache / "1.json").write_text("{not json")
    assert bdns.get_detail("1")["codigoBDNS"] == "1"
    old = __import__("time").time() - bdns.CACHE_TTL_SECONDS - 10
    os.utime(clean_cache / "1.json", (old, old))
    bdns._detail_cache.clear()
    bdns.get_detail("1")
    assert len(n) == 2


def test_detail_requests_are_parallel_but_at_most_four(clean_cache, monkeypatch):
    import threading
    import time
    lock, state = threading.Lock(), {"now": 0, "max": 0}

    def slow_get(path, **p):
        with lock:
            state["now"] += 1
            state["max"] = max(state["max"], state["now"])
        time.sleep(0.05)
        with lock:
            state["now"] -= 1
        return make(codigoBDNS=str(p["numConv"]))
    monkeypatch.setattr(bdns, "_get", slow_get)
    monkeypatch.setattr(bdns, "search", lambda *a, **k: [{"numeroConvocatoria": i} for i in range(20)])
    r = bdns.find_calls("x", since=date(2026, 5, 12), today=TODAY, expand=False)
    assert len(r.open_calls) == 20
    assert 2 <= state["max"] <= bdns.MAX_WORKERS


def test_period_text_is_kept_as_hint_for_calls_without_end_date():
    c = bdns.to_call(make(fechaFinSolicitud=None, textInicio="Día siguiente al BOP",
                          textFin="20 días hábiles desde la publicación"), TODAY)
    assert c["deadline_status"] == "unknown"
    assert c["text_end"] == "20 días hábiles desde la publicación" and c["text_start"] == "Día siguiente al BOP"
    assert bdns.to_call(make(textFin="  "), TODAY)["text_end"] is None
