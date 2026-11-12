data-sources
Data sources: how they work and what we tested
1. Spain: BDNS (Base de Datos Nacional de Subvenciones)
Official national grants database of the Spanish Ministry of Finance. Contains calls from the central
government (since 2014) and from regions and municipalities (since 2016). Free, public, updated daily,
no API key. Tested from Google Colab on 11 Nov 2026.
Base URL: https://www.infosubvenciones.es/bdnstrans
API docs (Swagger UI, HTML): https://www.infosubvenciones.es/bdnstrans/doc/swagger
Always send vpd=GE and a normal browser User-Agent header.
Endpoints (tested)
Purpose
Request
Notes
Search calls
GET /api/convocatorias/busqueda?vpd=GE&page=0&pageSize=50&...
Returns content (list) and totalElements
Call detail
GET /api/convocatorias?vpd=GE&numConv={numeroConvocatoria}
One request per call
Regions (tree with IDs)
GET /api/regiones?vpd=GE
Nested children; each node has id and descripcion like "ES51 - CATALUÑA"
Beneficiary types
GET /api/beneficiarios?vpd=GE
id 2 = PERSONAS JURÍDICAS QUE NO DESARROLLAN ACTIVIDAD ECONÓMICA (non-profits); 1 = individuals without economic activity; 3 = SMEs and self-employed; 4 = large companies
Themes
GET /api/finalidades?vpd=GE
e.g. culture, international cooperation, social services, each with an id
Search parameters (tested)
Parameter
Works?
Example / result
descripcion (keyword)
Yes
"discapacidad": 663,967 → 5,668
fechaDesde
Yes, format dd/mm/yyyy
"01/10/2026": 8,570 calls received since 1 Oct. ISO format gives HTTP 400
tiposBeneficiario
Yes
use 2 for non-profits (3 is SMEs)
regiones
Needs the numeric id from /api/regiones, not "ES51" (gives HTTP 400). Not tested with an id yet
abierto
No effect. Do not use
Search result fields: id, mrr, numeroConvocatoria, descripcion, descripcionLeng, fechaRecepcion, nivel1, nivel2, nivel3, codigoInvente.
The search result does not include the call type or deadlines, so each candidate needs a detail request.
Detail fields (tested)
id, organo, sedeElectronica, codigoBDNS, fechaRecepcion, instrumentos, tipoConvocatoria, presupuestoTotal, mrr, descripcion, descripcionLeng, tiposBeneficiarios, sectores, regiones, descripcionFinalidad, descripcionBasesReguladoras, urlBasesReguladoras, sePublicaDiarioOficial, abierto, fechaInicioSolicitud, fechaFinSolicitud, textInicio, textFin, ayudaEstado, urlAyudaEstado, fondos, reglamento, objetivos, sectoresProductos, documentos, anuncios, advertencia
Useful: tipoConvocatoria, fechaInicioSolicitud, fechaFinSolicitud (YYYY-MM-DD or null), tiposBeneficiarios
(list of {descripcion}), regiones (list of {descripcion}), presupuestoTotal, sedeElectronica,
urlBasesReguladoras, descripcionFinalidad, documentos.
Traps found in testing (handle in code)
Most calls are direct grants, not open competitions. In the last 150 calls: 121 "Concesión directa - instrumental", 1 "Concesión directa - canónica", only 28 "Concurrencia competitiva - canónica". Keep only tipoConvocatoria containing "competitiva".
The abierto flag is unreliable. Calls marked open were direct grants without deadlines. Decide "open" from fechaFinSolicitud >= today.
About 29% of calls have no end date (107 of 150 had one). Show as "verify" or drop.
Cancelled calls have "ANULADA" in descripcion. Drop them.
The non-profit category is broad (also universities, public foundations). The AI ranking must still check fit.
Texts are in Spanish, sometimes Catalan/Basque/Galician (descripcionLeng). Full rules are often PDFs linked from urlBasesReguladoras / documentos.
Links can be incomplete (e.g. "www.navarra.es"): normalise and check.
Test result: of 200 calls received since 1 Aug (with the wrong beneficiary code 3), 45 were competitive with a future
deadline. A relevant example: "Convocatòria concessió subvencions equitat i inclusió", Catalonia, €300,000, closes 3 Dec 2026.
Proposed search pipeline
Search: descripcion = keywords from the profile, fechaDesde = about 3–6 months back, tiposBeneficiario=2, region id if known. A few pages of 50.
Detail request per candidate (add a short pause, e.g. 0.2 s; cache results).
Code filters: competitive only → for non-profits → end date in future (or "verify") → not "ANULADA" → region = NGO's region or national ("ES - ESPAÑA").
Top ~20 to the AI for ranking.
Working example (Python)
import requests
BASE = "<https://www.infosubvenciones.es/bdnstrans>"
H = {"Accept": "application/json", "User-Agent": "Mozilla/5.0"}
r = requests.get(BASE + "/api/convocatorias/busqueda",
                 params={"vpd": "GE", "page": 0, "pageSize": 50,
                         "descripcion": "discapacidad", "fechaDesde": "01/08/2026",
                         "tiposBeneficiario": "2"}, headers=H, timeout=30)
calls = r.json()["content"]
d = requests.get(BASE + "/api/convocatorias",
                 params={"vpd": "GE", "numConv": calls[0]["numeroConvocatoria"]},
                 headers=H, timeout=30).json()
print(d["tipoConvocatoria"], d["fechaFinSolicitud"], d["tiposBeneficiarios"])
​
2. EU Funding & Tenders Portal
Public search endpoint used by the portal's own website. Public key, no registration. Not officially documented,
so keep a saved sample response in data/. Tested from Google Colab on 24 Oct 2026: 389 open and 621 forthcoming calls.
POST <https://api.tech.ec.europa.eu/search-api/prod/rest/search?apiKey=SEDIA&text=***&pageSize=50&pageNumber=1>
Body: multipart form with parts query and languages, both JSON, e.g.
query: {"bool":{"must":[{"terms":{"type":["1"]}},{"terms":{"status":["31094501","31094502"]}}]}}
languages: ["en"]
Status codes: 31094502 = open, 31094501 = forthcoming.
Metadata values come as lists: unwrap them.
Use text= for keywords ("social inclusion" gave 105 calls, "civil society" 59, "climate" 79).
Traps:
Some calls labelled open have 2022–2023 deadlines: check the deadline in code.
Keyword results mix NGO calls with research calls: filter by call ID prefix. Decided 12 Nov 2026: CERV-, ERASMUS-, CREA-CULT-, CREA-CROSS-, LIFE-, AMIF-, SOCPL-, EU4H- (CREA-MEDIA- dropped: film/TV/video games, not for social NGOs).
Many EU calls need a consortium, co-funding or a large minimum grant (e.g. €75,000): show these as flags.
3. Later (optional)
Short curated list of Spanish private foundations with social calls (e.g. Fundación "la Caixa"), as a JSON file with: name, themes, regions, typical amount, deadline type, link.
Web search for foundation grants (Claude web search tool), same guardrails.
