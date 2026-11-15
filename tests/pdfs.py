"""Hand-built PDFs for tests and the one real run (no PDF library needed). Text is cp1252 so accents work."""


def make_pdf(pages: list[list[str]]) -> bytes:
    """pages = list of pages, each a list of text lines. Returns a valid PDF that pypdf can read."""
    def esc(line: str) -> bytes:
        return line.encode("cp1252", "replace").replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)")

    n = len(pages)
    objs: list[bytes] = [b"<</Type/Catalog/Pages 2 0 R>>",
                         b"<</Type/Pages/Kids[" + b" ".join(b"%d 0 R" % (3 + 2 * i) for i in range(n)) + b"]/Count %d>>" % n]
    font_id = 3 + 2 * n
    for i, lines in enumerate(pages):
        ops = b"BT /F1 11 Tf 40 780 Td 14 TL\n" + b"".join(b"(" + esc(line) + b") Tj T*\n" for line in lines) + b"ET"
        objs.append(b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 595 842]/Contents %d 0 R/Resources<</Font<</F1 %d 0 R>>>>>>"
                    % (4 + 2 * i, font_id))
        objs.append(b"<</Length %d>>stream\n" % len(ops) + ops + b"\nendstream")
    objs.append(b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica/Encoding/WinAnsiEncoding>>")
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


REPORT_LINES = [
    "Memoria anual 2025 - Associació Fil d'Aigua (entidad ficticia)",
    "",
    "Quiénes somos",
    "Fil d'Aigua es una asociación sin ánimo de lucro de Girona, Cataluña, fundada en 2012.",
    "Nuestra misión es acompañar a personas mayores que viven solas para reducir su soledad no deseada",
    "y mejorar su bienestar mediante visitas de voluntariado, talleres de memoria y actividades intergeneracionales.",
    "",
    "Personas a las que atendemos",
    "Personas mayores de 65 años que viven solas en barrios de Girona y Salt, y sus familias cuidadoras.",
    "",
    "Equipo y voluntariado",
    "En 2025 trabajaron en la entidad 6 personas contratadas y colaboraron 48 personas voluntarias.",
    "",
    "Cuentas",
    "El presupuesto anual de 2025 fue de 185.000 euros, financiado con subvenciones y cuotas de socios.",
    "",
    "Líneas de trabajo",
    "Soledad no deseada, envejecimiento activo, voluntariado, salud y bienestar de personas mayores.",
    "",
    "Proyecto para 2026",
    "Queremos crear una red de 'vecinos amigos' en cuatro barrios: formar a jóvenes voluntarios y voluntarias",
    "para acompañar a personas mayores, con encuentros semanales en centros cívicos y apoyo telefónico.",
]
