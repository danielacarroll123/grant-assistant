"""rules_text: document choice, PDF extraction, fallbacks. Network is faked."""
import pytest

from sources import bdns, eu_portal, rules_text as rt

def make_pdf(text: str) -> bytes:
    """A tiny valid one-page PDF with `text` (offsets computed, so pypdf accepts it)."""
    stream = f"BT /F1 12 Tf 20 200 Td ({text}) Tj ET".encode()
    objs = [b"<</Type/Catalog/Pages 2 0 R>>", b"<</Type/Pages/Kids[3 0 R]/Count 1>>",
            b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 400 300]/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>",
            b"<</Length %d>>stream\n" % len(stream) + stream + b"\nendstream",
            b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>"]
    out, offsets = bytearray(b"%PDF-1.4\n"), []
    for i, o in enumerate(objs, 1):
        offsets.append(len(out))
        out += b"%d 0 obj\n" % i + o + b"\nendobj\n"
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1)
    for off in offsets:
        out += b"%010d 00000 n \n" % off
    out += b"trailer<</Root 1 0 R/Size %d>>\nstartxref\n%d\n%%%%EOF\n" % (len(objs) + 1, xref)
    return bytes(out)


PDF = make_pdf("Hello rules text for associations")

DOCS = [{"id": 1, "descripcion": "Anexo II modelo de solicitud", "nombreFic": "anexo.pdf"},
        {"id": 2, "descripcion": "Documento de la convocatoria en lengua cooficial", "nombreFic": "cat.pdf"},
        {"id": 3, "descripcion": "Documento de la convocatoria en español", "nombreFic": "conv.pdf"},
        {"id": 4, "descripcion": "Memoria", "nombreFic": "memoria.docx"}]
DETAIL = {"descripcion": "Subvenciones a asociaciones", "organo": {"nivel3": "Ayuntamiento X"}, "presupuestoTotal": 50000,
          "tiposBeneficiarios": [{"descripcion": "PERSONAS JURÍDICAS"}], "documentos": DOCS, "objetivos": []}
CALL = {"bdns_code": "123"}


@pytest.fixture(autouse=True)
def tmp_cache(monkeypatch, tmp_path):
    monkeypatch.setattr(rt, "CACHE_DIR", tmp_path / "rules")
    monkeypatch.setattr(bdns, "get_detail", lambda code, offline=False: DETAIL)


def test_pick_document_prefers_the_main_pdf_in_the_language():
    assert rt.pick_document(DOCS, "es")["id"] == 3
    assert rt.pick_document(DOCS, "ca")["id"] == 2
    assert rt.pick_document([{"id": 4, "nombreFic": "x.docx"}]) is None


def test_extract_pdf_text_and_cap():
    text, trunc = rt.extract_pdf_text(PDF)
    assert "Hello rules text" in text and not trunc
    text, trunc = rt.extract_pdf_text(PDF, cap=10)
    assert len(text) == 10 and trunc


def test_garbage_pdf_is_a_value_error():
    with pytest.raises(ValueError):
        rt.extract_pdf_text(b"not a pdf")


def long_pdf_text(monkeypatch, text, truncated=False):
    monkeypatch.setattr(rt, "_download", lambda doc_id: b"x")
    monkeypatch.setattr(rt, "extract_pdf_text", lambda data, cap=rt.MAX_CHARS: (text, truncated))


def test_bdns_rules_read_the_document(monkeypatch):
    long_pdf_text(monkeypatch, "Requisitos de las entidades. " * 20)
    r = rt.get_bdns_rules(CALL, "es")
    assert r.read_rules and "Requisitos" in r.text and "Subvenciones a asociaciones" in r.text
    assert r.doc_name == "conv.pdf" and "Memoria" in r.documents and not r.truncated and not r.notes


def test_truncated_rules_add_a_note(monkeypatch):
    long_pdf_text(monkeypatch, "x" * 500, truncated=True)
    r = rt.get_bdns_rules(CALL)
    assert r.truncated and any("Read the rest yourself" in n for n in r.notes)


def test_scanned_pdf_falls_back_with_a_note(monkeypatch):
    long_pdf_text(monkeypatch, "  ")
    r = rt.get_bdns_rules(CALL)
    assert not r.read_rules and any("scan" in n for n in r.notes) and "Subvenciones" in r.text


def test_missing_pypdf_falls_back_with_a_note(monkeypatch):
    monkeypatch.setattr(rt, "_download", lambda d: b"x")
    def boom(data, cap=0):
        raise ImportError("no pypdf")
    monkeypatch.setattr(rt, "extract_pdf_text", boom)
    r = rt.get_bdns_rules(CALL)
    assert not r.read_rules and any("pypdf" in n for n in r.notes)


def test_download_failure_falls_back(monkeypatch):
    def fail(doc_id):
        raise ValueError("the document could not be downloaded")
    monkeypatch.setattr(rt, "_download", fail)
    r = rt.get_bdns_rules(CALL)
    assert not r.read_rules and any("could not be read" in n for n in r.notes)


def test_offline_never_downloads(monkeypatch):
    monkeypatch.setattr(rt, "_download", lambda d: (_ for _ in ()).throw(AssertionError("network")))
    r = rt.get_bdns_rules(CALL, offline=True)
    assert not r.read_rules and any("Offline" in n for n in r.notes)


def test_detail_failure_is_a_note(monkeypatch):
    def fail(code, offline=False):
        raise bdns.BDNSError("down")
    monkeypatch.setattr(bdns, "get_detail", fail)
    r = rt.get_bdns_rules(CALL)
    assert r.text == "" and r.notes


def test_second_read_comes_from_cache(monkeypatch):
    n = {"d": 0}
    def dl(doc_id):
        n["d"] += 1
        return b"x"
    monkeypatch.setattr(rt, "_download", dl)
    monkeypatch.setattr(rt, "extract_pdf_text", lambda data, cap=0: ("Texto de las bases. " * 30, False))
    rt.get_bdns_rules(CALL)
    rt.get_bdns_rules(CALL)
    assert n["d"] == 1


EU_CALL = {"id": "CERV-2027-X", "title": "CERV-2027-X", "call_title": "Values call", "programme": "CERV",
           "type_of_action": "CERV Project Grants", "topics": ["Democracy"], "min_grant": None, "max_grant": 200000}


def test_eu_conditions_are_read_from_the_portal(monkeypatch):
    meta = {"identifier": ["CERV-2027-X"], "topicConditions": ["<div><h4>Conditions</h4><p>" + "Eligible: NGOs. " * 10 + "</p></div>"]}
    monkeypatch.setattr(eu_portal, "_post", lambda t, p, s: {"results": [{"metadata": meta}]})
    r = rt.get_eu_rules(EU_CALL)
    assert r.read_rules and "Eligible: NGOs." in r.text and "<" not in r.text and "Democracy" in r.text
    assert any("not the full call document" in n for n in r.notes)


def test_eu_failure_and_offline_fall_back(monkeypatch):
    def fail(t, p, s):
        raise eu_portal.EUPortalError("down")
    monkeypatch.setattr(eu_portal, "_post", fail)
    assert not rt.get_eu_rules(EU_CALL).read_rules
    assert any("Offline" in n for n in rt.get_eu_rules(EU_CALL, offline=True).notes)
