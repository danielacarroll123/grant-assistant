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


def test_link_falls_back_to_bases_then_bdns_page():
    assert bdns.best_link(make()) == ("https://sede.example.es/x", "sede")
    assert bdns.best_link(make(sedeElectronica=None)) == ("https://example.es/bases", "bases")
    link, source = bdns.best_link(make(sedeElectronica=None, urlBasesReguladoras="texto sin enlace"))
    assert source == "bdns" and link.endswith("/convocatorias/900001")
    assert bdns.best_link(make(sedeElectronica=None, urlBasesReguladoras=None, codigoBDNS=None)) == (None, "none")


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
