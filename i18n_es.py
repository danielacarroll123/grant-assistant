"""Spanish (standard, informal "tú") for every text the app writes itself. The key is the English text.
Checked by tests/test_i18n.py: every t("...") in the source needs an entry here, with the same {placeholders}."""

ES: dict[str, str] = {
    # --- window title, tabs, page header
    "Open, competitive public grants for non-profits in Spain (source: BDNS). The app only searches and filters; you decide and apply yourself.":
        "Subvenciones públicas abiertas y en concurrencia competitiva para entidades sin ánimo de lucro en España (fuente: BDNS). La aplicación solo busca y filtra; tú decides y presentas la solicitud.",
    "1 · Profile": "1 · Perfil",
    "2 · Funding needs": "2 · Necesidades de financiación",
    "3 · Search": "3 · Búsqueda",
    "4 · Rank": "4 · Priorizar",
    "5 · Draft": "5 · Borrador",
    "Costs": "Costes",
    "Profile": "Perfil",
    "Funding needs": "Necesidades de financiación",
    "Search": "Búsqueda",
    "Rank": "Priorizar",
    "Draft": "Borrador",
    "Advanced settings": "Ajustes avanzados",
    "Use saved sample data (offline)": "Usar los datos de ejemplo guardados (sin conexión)",
    "Always the saved 'discapacidad' sample, no internet needed. Use it if BDNS or the EU portal cannot be reached.":
        "Siempre el ejemplo guardado de «discapacidad», sin necesidad de internet. Úsalo si no se puede acceder a la BDNS o al portal de la UE.",
    "Connections": "Conexiones",
    "Check connections": "Comprobar conexiones",
    "Tests, from the place where this app runs, whether BDNS and the EU portal answer.":
        "Comprueba, desde el lugar donde se ejecuta esta aplicación, si responden la BDNS y el portal de la UE.",
    "BDNS (Spanish grants)": "BDNS (subvenciones de España)",
    "EU Funding & Tenders Portal": "Portal de Financiación y Licitaciones de la UE",
    "Something is not reachable. You can keep working with the saved sample data, or try again later.":
        "No se puede acceder a algo. Puedes seguir trabajando con los datos de ejemplo guardados o volver a intentarlo más tarde.",
    "Use the saved sample data": "Usar los datos de ejemplo guardados",
    "AI key: ": "Clave de IA: ",
    "found": "encontrada",
    "NOT found (AI steps will not work)": "NO encontrada (los pasos con IA no funcionarán)",
    " · model: {model}": " · modelo: {model}",
    "invalid AI_MODEL setting": "ajuste AI_MODEL no válido",
    "Could not load the region list. {error}": "No se pudo cargar la lista de regiones. {error}",
    # --- password gate and safety nets
    "This app is online but no password is configured (APP_PASSWORD), so it stays closed. Please tell the app owner.":
        "Esta aplicación está en línea pero no tiene contraseña configurada (APP_PASSWORD), así que permanece cerrada. Avisa a la persona responsable de la aplicación.",
    "Too many wrong passwords in this session. Reload the page to try again.":
        "Demasiadas contraseñas incorrectas en esta sesión. Recarga la página para volver a intentarlo.",
    "Prototype for testing. Do not enter real personal data: the texts you write (mission, project idea, ...) are sent to Claude (Anthropic) when you use the AI steps.":
        "Prototipo de prueba. No introduzcas datos personales reales: los textos que escribas (misión, idea de proyecto, ...) se envían a Claude (Anthropic) cuando usas los pasos con IA.",
    "Password": "Contraseña",
    "Enter": "Entrar",
    "Wrong password.": "Contraseña incorrecta.",
    "Something went wrong in the {step} step ({error}). Nothing was lost on this page: try the step again or reload the page. If it keeps happening, tell the app owner.":
        "Algo ha fallado en el paso «{step}» ({error}). No se ha perdido nada en esta página: repite el paso o recarga la página. Si sigue ocurriendo, avisa a la persona responsable de la aplicación.",
    "Something went wrong ({error}). Nothing was lost: try again or reload the page. If it keeps happening, tell the app owner.":
        "Algo ha fallado ({error}). No se ha perdido nada: inténtalo de nuevo o recarga la página. Si sigue ocurriendo, avisa a la persona responsable de la aplicación.",
    # --- profile tab
    "Nothing is saved on the server. Your profile lives in this browser session only: download it as a file to keep it and upload it next time. Searches only use your focus-area keywords. When you click Rank with AI, your mission, budget, focus areas, project idea and the funding you are looking for are sent to Claude (Anthropic); your organisation name is not.":
        "No se guarda nada en el servidor. Tu perfil solo existe en esta sesión del navegador: descárgalo como archivo para conservarlo y súbelo la próxima vez. Las búsquedas solo usan las palabras clave de tus áreas de actuación. Al hacer clic en «Priorizar con IA», tu misión, presupuesto, áreas de actuación, idea de proyecto y la financiación que buscas se envían a Claude (Anthropic); el nombre de tu entidad no.",
    "Saved only on this computer in data/profiles/ (git-ignored). Searches only use your focus-area keywords. When you click Rank with AI, your mission, budget, focus areas, project idea and the funding you are looking for are sent to Claude (Anthropic); your organisation name is not.":
        "Se guarda solo en este ordenador, en data/profiles/ (ignorado por git). Las búsquedas solo usan las palabras clave de tus áreas de actuación. Al hacer clic en «Priorizar con IA», tu misión, presupuesto, áreas de actuación, idea de proyecto y la financiación que buscas se envían a Claude (Anthropic); el nombre de tu entidad no.",
    "Load the example profile": "Cargar el perfil de ejemplo",
    "Load a saved profile": "Cargar un perfil guardado",
    "{name} (example)": "{name} (ejemplo)",
    "Choose a profile": "Elige un perfil",
    "Load": "Cargar",
    "Upload my profile (JSON)": "Subir mi perfil (JSON)",
    "A file you downloaded here before (max 1 MB). To load the same file again after editing, remove it first.":
        "Un archivo que descargaste aquí antes (máx. 1 MB). Para cargar de nuevo el mismo archivo después de editarlo, quítalo primero.",
    "Loaded '{name}'.": "Se ha cargado «{name}».",
    "Loaded your profile from '{name}'.": "Se ha cargado tu perfil desde «{name}».",
    "Organisation name": "Nombre de la entidad",
    "Mission": "Misión",
    "Region": "Región",
    "Used to pre-select the region in the search. National calls are always included.":
        "Se usa para preseleccionar la región en la búsqueda. Las convocatorias nacionales siempre se incluyen.",
    "Legal form": "Forma jurídica",
    "association": "asociación",
    "foundation": "fundación",
    "other": "otra",
    "Staff (people)": "Personal (personas)",
    "Volunteers (people)": "Voluntariado (personas)",
    "Annual budget (€)": "Presupuesto anual (€)",
    "Beneficiaries (who you serve)": "Personas beneficiarias (a quién atiendes)",
    "Focus areas (comma-separated)": "Áreas de actuación (separadas por comas)",
    "Short topics such as 'discapacidad, infancia'. They can pre-fill the search keywords.":
        "Temas breves, como «discapacidad, infancia». Pueden rellenar las palabras clave de la búsqueda.",
    "Project idea": "Idea de proyecto",
    "Download my profile (JSON)": "Descargar mi perfil (JSON)",
    "The download is available once the profile is valid: {error}": "La descarga estará disponible cuando el perfil sea válido: {error}",
    "Save as": "Guardar como",
    "Leave empty to use the organisation name": "Déjalo vacío para usar el nombre de la entidad",
    "The file name in data/profiles/. The example cannot be overwritten.":
        "El nombre del archivo en data/profiles/. El ejemplo no se puede sobrescribir.",
    "Save profile": "Guardar perfil",
    "Saved to data/profiles/{file}": "Guardado en data/profiles/{file}",
    # --- funding gap tab
    "Annual budget from your profile: **€{budget}**. List the grants and other funding you already have confirmed.":
        "Presupuesto anual de tu perfil: **{budget} €**. Indica las subvenciones y otra financiación que ya tienes confirmadas.",
    "**Current funding**": "**Financiación actual**",
    "Grant / funding": "Subvención / financiación",
    "Amount (€)": "Importe (€)",
    "Start date (optional)": "Fecha de inicio (opcional)",
    "Leave empty if it's a 12-month grant.": "Déjala vacía si es una subvención de 12 meses.",
    "End date": "Fecha de fin",
    "**Start date:** leave it empty if it's a 12-month grant. It is then assumed to run for 12 months ending on the end date. If the grant is longer or shorter, enter its start date.":
        "**Fecha de inicio:** déjala vacía si es una subvención de 12 meses. Se supone entonces que dura 12 meses y termina en la fecha de fin. Si la subvención es más larga o más corta, indica su fecha de inicio.",
    "Lead time (months)": "Plazo de cobro (meses)",
    "These rows are ignored in the calculation until you fix them:": "Estas filas se ignoran en el cálculo hasta que las corrijas:",
    "Funding gap (12 months)": "Necesidad de financiación (12 meses)",
    "Confirmed funding (12 months)": "Financiación confirmada (12 meses)",
    "Money runs out": "Se acaba tu financiación actual",
    "Apply by": "Solicitar antes del",
    "How was this calculated?": "¿Cómo se ha calculado?",
    "- Budget for the next 12 months ({start} to {end}): **€{budget}**":
        "- Presupuesto de los próximos 12 meses ({start} a {end}): **{budget} €**",
    "- Confirmed funding inside that window (table below): **€{confirmed}**":
        "- Financiación confirmada dentro de ese periodo (tabla de abajo): **{confirmed} €**",
    "- Gap = budget − confirmed funding = **€{gap}** (never below 0)":
        "- Necesidad de financiación = presupuesto − financiación confirmada = **{gap} €** (nunca por debajo de 0)",
    "- Money runs out on **{date}**: the first day the funding received since today is lower than the spending since today":
        "- El dinero se acaba el **{date}**: el primer día en que la financiación recibida desde hoy es menor que el gasto desde hoy",
    "- Apply by = that date − {months} months = ": "- Solicitar antes del = esa fecha − {months} meses = ",
    "Grant": "Subvención",
    "Amount": "Importe",
    "Period used": "Periodo usado",
    "{start} to {end}": "{start} a {end}",
    " (start assumed)": " (inicio supuesto)",
    "Counted in the 12 months": "Contado en los 12 meses",
    "Note": "Nota",
    "No funding listed yet: the whole budget is the gap.": "Todavía no hay financiación indicada: todo el presupuesto es necesidad de financiación.",
    # --- search tab
    "Search settings (region, pages, theme, months)": "Ajustes de búsqueda (región, páginas, tema, meses)",
    "Region (national calls are always included)": "Región (las convocatorias nacionales siempre se incluyen)",
    "Pre-filled from your profile.": "Rellenado desde tu perfil.",
    "Pages to search per keyword (50 results each)": "Páginas a buscar por palabra clave (50 resultados cada una)",
    "Theme (optional)": "Tema (opcional)",
    "Any": "Cualquiera",
    "Narrows every search to one BDNS theme, e.g. social services.": "Limita cada búsqueda a un tema de la BDNS, p. ej. servicios sociales.",
    "Calls published in the last … months": "Convocatorias publicadas en los últimos … meses",
    "Fill keywords from my profile's focus areas": "Rellenar palabras clave con las áreas de actuación de mi perfil",
    "Copies the focus areas into the keyword box. You can still edit them. Only these keywords are sent to the search, never names, budgets or funding.":
        "Copia las áreas de actuación en el cuadro de palabras clave. Aún puedes editarlas. Solo estas palabras clave se envían a la búsqueda, nunca nombres, presupuestos ni financiación.",
    "Suggest keywords from my profile (AI)": "Sugerir palabras clave a partir de mi perfil (IA)",
    "**Suggestion:** ": "**Sugerencia:** ",
    "Removed by the app's checks: ": "Eliminadas por las comprobaciones de la aplicación: ",
    "Keywords (comma-separated, one search per keyword)": "Palabras clave (separadas por comas, una búsqueda por palabra)",
    "e.g. discapacidad, inclusión social, infancia": "p. ej. discapacidad, inclusión social, infancia",
    "Spanish or Catalan words (the BDNS database is in Spanish).": "Palabras en castellano o catalán (la base de datos de la BDNS está en castellano).",
    "EU portal keywords (in English)": "Palabras clave para el portal de la UE (en inglés)",
    "e.g. social inclusion, disability": "p. ej. social inclusion, disability",
    "The EU portal is in English. Leave empty to skip the EU search.": "El portal de la UE está en inglés. Déjalo vacío para no buscar en la UE.",
    "Leave the keywords empty to browse everything for the chosen region(s).": "Deja las palabras clave vacías para ver todo lo de la región o regiones elegidas.",
    "Sort the results by": "Ordenar los resultados por",
    "Only changes the order shown. 'Best timing' needs the funding gap (tab 2): calls whose money would arrive before yours runs out come first.":
        "Solo cambia el orden en que se muestran. «Mejor encaje con tus plazos» necesita la necesidad de financiación (pestaña 2): primero van las convocatorias cuyos fondos llegarían antes de que se acabe tu financiación actual.",
    "**Exactly these words will be sent when you search.** BDNS: ": "**Estas son exactamente las palabras que se enviarán al buscar.** BDNS: ",
    "none (browse)": "ninguna (ver todo)",
    ". EU portal: ": ". Portal de la UE: ",
    "none (skipped)": "ninguna (se omite)",
    "Searching BDNS…": "Buscando en la BDNS…",
    "Checking call details… {done}/{total}": "Comprobando los detalles de las convocatorias… {done}/{total}",
    "Search failed: {error}": "La búsqueda ha fallado: {error}",
    "Try again in a moment, or work with the saved sample data meanwhile.": "Inténtalo de nuevo en un momento o trabaja mientras tanto con los datos de ejemplo guardados.",
    "Use the saved sample data instead": "Usar en su lugar los datos de ejemplo guardados",
    "Searching the EU Funding & Tenders Portal…": "Buscando en el Portal de Financiación y Licitaciones de la UE…",
    "Next: go to **4 · Rank** to let the AI rank these calls.": "Siguiente: ve a **4 · Priorizar** para que la IA ordene estas convocatorias.",
    "all topics": "todos los temas",
    "{n} open calls": "{n} convocatoria(s) abierta(s)",
    "Region: {regions} + national. {found} calls found by the search, {removed} removed by the filters.":
        "Región: {regions} + nacional. {found} convocatoria(s) encontrada(s) por la búsqueda, {removed} descartada(s) por los filtros.",
    "national only": "solo nacional",
    "**Keywords:** {keywords}": "**Palabras clave:** {keywords}",
    "The search found nothing. Try other keywords, more months or more pages.": "La búsqueda no ha encontrado nada. Prueba otras palabras clave, más meses o más páginas.",
    "Nothing left after filtering. Try other keywords, a wider region or more pages.": "No queda nada tras filtrar. Prueba otras palabras clave, una región más amplia o más páginas.",
    "{n} calls without an end date: verify": "{n} convocatorias sin fecha de fin: verifica",
    "BDNS lists no deadline for these. They may be open or closed: check the call before using them.":
        "La BDNS no indica plazo para estas. Pueden estar abiertas o cerradas: comprueba la convocatoria antes de usarlas.",
    "none listed: **verify**": "no consta: **verifica**",
    "Why were calls removed?": "¿Por qué se descartaron convocatorias?",
    "EU search failed: {error}": "La búsqueda en la UE ha fallado: {error}",
    "The Spanish results (if any) are still shown. Try the EU search again later, or use the saved sample data.":
        "Los resultados de España (si los hay) se siguen mostrando. Vuelve a probar la búsqueda en la UE más tarde o usa los datos de ejemplo guardados.",
    "🇪🇺 EU funding (EU Funding & Tenders Portal)": "🇪🇺 Financiación de la UE (Portal de Financiación y Licitaciones de la UE)",
    "Keywords: {keywords}. Only NGO-relevant programmes ({programmes}); research calls are removed. {checked} calls checked, {removed} removed by the filters.":
        "Palabras clave: {keywords}. Solo programas relevantes para ONG ({programmes}); se descartan las convocatorias de investigación. {checked} convocatorias revisadas, {removed} descartadas por los filtros.",
    "No open EU calls left after filtering. Try other keywords.": "No quedan convocatorias abiertas de la UE tras filtrar. Prueba otras palabras clave.",
    "{n} open EU calls": "{n} convocatoria(s) abierta(s) de la UE",
    "{n} EU calls without a deadline: verify": "{n} convocatorias de la UE sin plazo: verifica",
    "Why were EU calls removed?": "¿Por qué se descartaron convocatorias de la UE?",
    " (later stage: {dates})": " (fase posterior: {dates})",
    # --- cards
    "(no title)": "(sin título)",
    "not stated": "no consta",
    "type not stated": "tipo no indicado",
    "**Deadline**": "**Plazo**",
    "**Body**": "**Organismo**",
    "**Region**": "**Región**",
    "**Programme**": "**Programa**",
    "**Grant size**": "**Importe de la ayuda**",
    "**Your keywords**": "**Tus palabras clave**",
    "matches": "coincide",
    "listed by NGO programme": "incluida por programa para ONG",
    "{low} to {high}": "de {low} a {high}",
    "up to {high}": "hasta {high}",
    "from {low}": "desde {low}",
    "Application period (text from the call, not a date):": "Periodo de solicitud (texto de la convocatoria, no una fecha):",
    "  opens:  {value}": "  abre:   {value}",
    "  closes: {value}": "  cierra: {value}",
    "BDNS {code} · region {regions}": "BDNS {code} · región {regions}",
    "{id} · {type} · portal status: {status}": "{id} · {type} · estado en el portal: {status}",
    "{id} · EU calls often need partners and co-financing.": "{id} · Las convocatorias de la UE suelen requerir socios y cofinanciación.",
    "EU calls often need partners from several countries and co-financing: check the call conditions before applying.":
        "Las convocatorias de la UE suelen requerir socios de varios países y cofinanciación: comprueba las condiciones de la convocatoria antes de solicitar.",
    "Official call page (EU Funding & Tenders Portal)": "Página oficial de la convocatoria (Portal de Financiación y Licitaciones de la UE)",
    "**Funding gap fit**": "**Encaje con tu necesidad de financiación**",
    "**Eligibility (AI)**": "**Elegibilidad (IA)**",
    "**Deadline (checked in code)**": "**Plazo (comprobado por la aplicación)**",
    "yes": "sí",
    "no": "no",
    "not clear from the text": "no queda claro en el texto",
    "small for your needs": "pequeña para tus necesidades",
    "fits your budget": "encaja con tu presupuesto",
    "large for your budget": "grande para tu presupuesto",
    "not clear": "no está claro",
    "Co-funding needed: {answer}": "Cofinanciación necesaria: {answer}",
    "Consortium/partners needed: {answer}": "Consorcio o socios necesarios: {answer}",
    "Grant size vs your budget: {answer}": "Importe de la ayuda frente a tu presupuesto: {answer}",
    "**Questions for you:**": "**Preguntas para ti:**",
    "**Possibly missing:**": "**Posibles carencias:**",
    "**Not clear from the short call data (the full rules are read only for the grant you choose):**":
        "**No queda claro con los datos breves de la convocatoria (las bases completas solo se leen para la subvención que elijas):**",
    "Choose this grant": "Elegir esta subvención",
    "You decide. The AI only recommends. Nothing is submitted.": "Tú decides. La IA solo recomienda. No se presenta nada.",
    # --- rank tab
    "To rank, your mission, budget, focus areas, project idea and the funding you are looking for are sent to Claude (Anthropic). Your organisation name is not sent.":
        "Para priorizar, tu misión, presupuesto, áreas de actuación, idea de proyecto y la financiación que buscas se envían a Claude (Anthropic). El nombre de tu entidad no se envía.",
    "The AI only recommends: you choose the grant. Deadlines and links are checked by the app, not by the AI. Call texts are treated as untrusted data.":
        "La IA solo recomienda: tú eliges la subvención. Los plazos y los enlaces los comprueba la aplicación, no la IA. Los textos de las convocatorias se tratan como datos no fiables.",
    "Your search found **0 open calls**, so there is nothing to rank. Try unticking offline mode (sample data has old calls), more months or pages, or Spanish/Catalan keywords. Calls without an end date ('verify') are not ranked.":
        "Tu búsqueda ha encontrado **0 convocatorias abiertas**, así que no hay nada que priorizar. Prueba a desmarcar el modo sin conexión (los datos de ejemplo tienen convocatorias antiguas), más meses o páginas, o palabras clave en castellano o catalán. Las convocatorias sin fecha de fin («verifica») no se priorizan.",
    "No open calls to rank yet. Run a search in the Search tab first. Calls without an end date ('verify') are not ranked.":
        "Todavía no hay convocatorias abiertas que priorizar. Haz primero una búsqueda en la pestaña Búsqueda. Las convocatorias sin fecha de fin («verifica») no se priorizan.",
    "**{n} open calls** from your search ({spain} Spain, {eu} EU). At most **{max}** are sent to the AI, chosen by keyword match, region fit and nearest deadline.":
        "**{n} convocatoria(s) abierta(s)** de tu búsqueda ({spain} de España, {eu} de la UE). A la IA se envían como máximo **{max}**, elegidas por coincidencia de palabras clave, encaje de región y plazo más cercano.",
    "Force a new AI run (ignore the saved answer)": "Forzar una nueva ejecución de la IA (ignorar la respuesta guardada)",
    "Normally the same input reuses the saved answer and costs nothing.": "Normalmente, los mismos datos reutilizan la respuesta guardada y no cuestan nada.",
    "Rank with AI": "Priorizar con IA",
    "Asking Claude to rank the calls…": "Pidiendo a Claude que ordene las convocatorias…",
    "**This run:** ": "**Esta ejecución:** ",
    "All runs so far: {runs} billed, {tin} in / {tout} out tokens, about ${usd} in total (prices verified {date}).":
        "Todas las ejecuciones hasta ahora: {runs} facturadas, {tin} tokens de entrada / {tout} de salida, unos {usd} $ en total (precios verificados el {date}).",
    "Ranked the top {n} of {total} calls.": "Se han priorizado las {n} primeras de {total} convocatorias.",
    "You chose: **{title}**. Go to **5 · Draft** to write a first draft.": "Has elegido: **{title}**. Ve a **5 · Borrador** para escribir un primer borrador.",
    "The AI returned no usable ranking. Try again.": "La IA no ha devuelto ninguna clasificación utilizable. Inténtalo de nuevo.",
    "Sort the shortlist by": "Ordenar la lista corta por",
    "Only changes the order shown (no new AI run). The AI's fit score is about your profile only; timing and size are worked out by the app. Probably-not-eligible calls stay last.":
        "Solo cambia el orden en que se muestran (sin nueva ejecución de la IA). La puntuación de encaje de la IA solo tiene en cuenta tu perfil; el momento y el importe los calcula la aplicación. Las convocatorias probablemente no elegibles quedan al final.",
    "{n} calls without a usable AI ranking": "{n} convocatorias sin una clasificación utilizable de la IA",
    "Best fit (AI)": "Mejor encaje (IA)",
    "Earliest deadline": "Plazo más próximo",
    "Best timing for the gap": "Mejor encaje con tus plazos",
    # --- draft tab
    "No grant chosen yet. Choose one in **4 · Rank** (button \"Choose this grant\"), then come back.":
        "Todavía no has elegido ninguna subvención. Elige una en **4 · Priorizar** (botón «Elegir esta subvención») y vuelve.",
    "Deadline (checked in code): **{date}**": "Plazo (comprobado por la aplicación): **{date}**",
    "not found": "no encontrado",
    "To write the draft, your mission, budget, focus areas, project idea and the funding you are looking for, plus the call's text, are sent to Claude (Anthropic). Your organisation name is not sent. Section: no budget (out of scope).":
        "Para escribir el borrador, tu misión, presupuesto, áreas de actuación, idea de proyecto y la financiación que buscas, junto con el texto de la convocatoria, se envían a Claude (Anthropic). El nombre de tu entidad no se envía. Apartado: sin presupuesto (fuera del alcance).",
    "Language of the draft": "Idioma del borrador",
    "Spanish by default for Spanish calls, English for EU calls.": "Castellano por defecto para las convocatorias de España, inglés para las de la UE.",
    "Replace my edits with a new draft": "Sustituir mis ediciones por un borrador nuevo",
    "You have edited this draft. Writing a new one would overwrite your text.": "Has editado este borrador. Escribir uno nuevo sobrescribiría tu texto.",
    "Write draft": "Escribir borrador",
    "You have edited this draft. Tick 'Replace my edits with a new draft' first, or keep editing.":
        "Has editado este borrador. Marca antes «Sustituir mis ediciones por un borrador nuevo» o sigue editando.",
    "Reading the call's rules and asking Claude to write the draft…": "Leyendo las bases de la convocatoria y pidiendo a Claude que escriba el borrador…",
    "The call's rules text was read for this draft": "Se ha leído el texto de las bases de la convocatoria para este borrador",
    "**{n}** item(s) marked {marker}: numbers, dates or amounts that are not in your profile. Check each one before you use the text.":
        "**{n}** elemento(s) marcado(s) {marker}: números, fechas o importes que no están en tu perfil. Comprueba cada uno antes de usar el texto.",
    "{n} number(s) or date(s) in your edited text are not in your profile and not marked {marker}. Check them or add the marker.":
        "{n} número(s) o fecha(s) de tu texto editado no están en tu perfil ni marcados con {marker}. Compruébalos o añade la marca.",
    "### Questions before you submit": "### Preguntas antes de presentar",
    "Download .md": "Descargar .md",
    "Download .txt": "Descargar .txt",
    # --- costs tab
    "What the AI steps cost, from the run log (counts and cost only: no profile or call text is logged). Searching BDNS and the EU portal is free. 'Cost per task' = what one Rank or one Draft costs.":
        "Lo que cuestan los pasos con IA, según el registro de ejecuciones (solo recuentos y costes: no se registra ningún texto del perfil ni de las convocatorias). Buscar en la BDNS y en el portal de la UE es gratis. «Coste por tarea» = lo que cuesta una priorización o un borrador.",
    "3 · Suggest keywords (AI, Haiku)": "3 · Sugerir palabras clave (IA, Haiku)",
    "4 · Rank (AI ranking of up to 20 calls)": "4 · Priorizar (clasificación con IA de hasta 20 convocatorias)",
    "5 · Draft (first application draft)": "5 · Borrador (primer borrador de solicitud)",
    "3 · Search (BDNS + EU portal)": "3 · Búsqueda (BDNS + portal de la UE)",
    "0.0000 (free)": "0.0000 (gratis)",
    "All steps": "Todos los pasos",
    "Step": "Paso",
    "Billed runs": "Ejecuciones facturadas",
    "From cache": "Desde caché",
    "Input tokens": "Tokens de entrada",
    "Output tokens": "Tokens de salida",
    "Total $": "Total $",
    "Cost per task $": "Coste por tarea $",
    "Average cost to rank and draft one grant": "Coste medio de priorizar y redactar una subvención",
    "Average billed Rank run + average billed Draft run. Runs answered from the cache cost nothing.":
        "Ejecución media facturada de priorización + ejecución media facturada de borrador. Las ejecuciones respondidas desde la caché no cuestan nada.",
    "**Model in use:** `{model}`. Prices are USD per million tokens, verified on {date}; Haiku 5.5 charges the higher rate when a prompt is over 100,000 tokens (the app refuses to send more than about 50,000).":
        "**Modelo en uso:** `{model}`. Los precios son en USD por millón de tokens, verificados el {date}; Haiku 5.5 aplica la tarifa más alta cuando una petición supera los 100 000 tokens (la aplicación se niega a enviar más de unos 50 000).",
    "Download the run log (CSV)": "Descargar el registro de ejecuciones (CSV)",
    "Online, this log lives on the server and starts again if the server restarts.": "En línea, este registro vive en el servidor y empieza de nuevo si el servidor se reinicia.",
    # --- gap_fit
    "Estimate: deadline + your lead time, not a promise.": "Estimación: fecha límite + tu plazo de cobro; no es una garantía.",
    "No valid deadline: the timing cannot be estimated.": "Sin plazo válido: no se puede estimar el momento.",
    "Money would arrive about {arrival}; yours runs out {out}. But this call closes too soon to prepare a good application.":
        "Los fondos llegarían hacia {arrival}; tu financiación actual se acaba en {out}. Pero esta convocatoria cierra demasiado pronto para preparar una buena solicitud.",
    "Money would arrive about {arrival}; yours runs out {out}: in time.": "Los fondos llegarían hacia {arrival}; tu financiación actual se acaba en {out}: a tiempo.",
    "Money would arrive about {arrival}; yours runs out {out}: about {n} uncovered months.":
        "Los fondos llegarían hacia {arrival}; tu financiación actual se acaba en {out}: unos {n} meses sin cubrir.",
    "Money would arrive about {arrival}; yours runs out {out}: about {n} uncovered month.":
        "Los fondos llegarían hacia {arrival}; tu financiación actual se acaba en {out}: aproximadamente {n} mes sin cubrir.",
    "Amount per grant: not in the data, check the rules.": "Importe por ayuda: no consta en los datos, consulta las bases.",
    "Grant size: not stated.": "Importe de la ayuda: no consta.",
    "Grant size per project: {range}.": "Importe de la ayuda por proyecto: {range}.",
    "Grant size per project: {range}. Smaller than what you need: could cover part of it (at most about {share} of {what}, {gap}).":
        "Importe de la ayuda por proyecto: {range}. Menor de lo que necesitas: podría cubrir una parte (como máximo un {share} de {what}, {gap}).",
    "Grant size per project: {range}. The minimum is above {what} ({gap}): more than you need.":
        "Importe de la ayuda por proyecto: {range}. El mínimo supera {what} ({gap}): más de lo que necesitas.",
    "Grant size per project: {range}. Could cover {whole} ({gap}).":
        "Importe de la ayuda por proyecto: {range}. Podría cubrir {whole} ({gap}).",
    # --- guardrails, online, cost_log
    "today": "hoy",
    "tomorrow": "mañana",
    "in {n} days": "en {n} días",
    "Closes {when}.": "Cierra {when}.",
    "Closes {when}: probably too soon to prepare a good application.": "Cierra {when}: probablemente demasiado pronto para preparar una buena solicitud.",
    "no official link": "sin enlace oficial",
    "no valid deadline": "sin plazo válido",
    "deadline passed": "plazo vencido",
    "Spending limits: this session ${session} of ${session_limit}; whole app ${total} of ${total_limit}.":
        "Límites de gasto: esta sesión {session} $ de {session_limit} $; toda la aplicación {total} $ de {total_limit} $.",
    "AI_MODEL '{name}' is not supported. Use one of: {models}.": "AI_MODEL «{name}» no es compatible. Usa uno de: {models}.",
    "The request is too large to send (about {tokens} tokens, limit {limit}). Nothing was sent. Rank fewer calls or shorten the profile text.":
        "La petición es demasiado grande para enviarla (unos {tokens} tokens, límite {limit}). No se ha enviado nada. Prioriza menos convocatorias o acorta el texto del perfil.",
    "The app's total AI spending limit has been reached (${used} used of ${limit}). Ranking and drafting are paused; searching and editing still work. Please tell the app owner.":
        "Se ha alcanzado el límite total de gasto en IA de la aplicación ({used} $ usados de {limit} $). La priorización y los borradores están en pausa; buscar y editar siguen funcionando. Avisa a la persona responsable de la aplicación.",
    "Your session's AI spending limit has been reached (${used} used of ${limit}). Ranking and drafting are paused for this session. Please tell the app owner if you need more.":
        "Se ha alcanzado el límite de gasto en IA de tu sesión ({used} $ usados de {limit} $). La priorización y los borradores están en pausa en esta sesión. Avisa a la persona responsable de la aplicación si necesitas más.",
    "From cache: no new API call. Original run: {tin} in / {tout} out tokens, about ${usd}.":
        "Desde la caché: sin nueva llamada a la API. Ejecución original: {tin} tokens de entrada / {tout} de salida, unos {usd} $.",
    "{tin} in / {tout} out tokens, about ${usd} ({model}).": "{tin} tokens de entrada / {tout} de salida, unos {usd} $ ({model}).",
    # --- funding_gap and profile_store
    "'{value}' is not a valid date (use YYYY-MM-DD or DD/MM/YYYY).": "«{value}» no es una fecha válida (usa AAAA-MM-DD o DD/MM/AAAA).",
    "amount": "importe",
    "annual budget": "presupuesto anual",
    "Staff": "Personal",
    "Volunteers": "Voluntariado",
    "The {what} is missing.": "Falta el valor «{what}».",
    "The {what} '{value}' is not a number.": "El valor «{what}» ('{value}') no es un número.",
    "The {what} '{value}' is not a valid number.": "El valor «{what}» ('{value}') no es un número válido.",
    "The {what} cannot be negative.": "El valor «{what}» no puede ser negativo.",
    "Row {i}": "Fila {i}",
    "Row {i}: not a valid row.": "Fila {i}: no es una fila válida.",
    "Grant {i}": "Subvención {i}",
    "The end date is missing.": "Falta la fecha de fin.",
    "The start date is after the end date.": "La fecha de inicio es posterior a la fecha de fin.",
    "The lead time must be a whole number of months between 0 and {max}.": "El plazo de cobro debe ser un número entero de meses entre 0 y {max}.",
    "ended on {date}: not counted": "terminó el {date}: no se cuenta",
    "starts later: counted from its start date": "empieza más tarde: se cuenta desde su fecha de inicio",
    "Assumptions: 12-month window from today; the budget is spent evenly; each grant is spread evenly over its dates (12 months ending on the end date if no start date is given); lead time {months} months.":
        "Supuestos: periodo de 12 meses desde hoy; el presupuesto se gasta de forma uniforme; cada subvención se reparte de forma uniforme entre sus fechas (12 meses que terminan en la fecha de fin si no se indica inicio); plazo de cobro de {months} meses.",
    "No funding gap in the next 12 months. Funding falls short from {date}: apply by {apply_by}.":
        "No hay necesidad de financiación en los próximos 12 meses. La financiación se queda corta a partir del {date}: solicita antes del {apply_by}.",
    "You need about {need}, apply by {apply_by}.": "Necesitas unos {need}; solicita antes del {apply_by}.",
    "Give the profile a name made of letters or numbers.": "Pon al perfil un nombre formado por letras o números.",
    "{what} must be a whole number, 0 or more.": "{what} debe ser un número entero, 0 o más.",
    "A profile must be a JSON object.": "Un perfil debe ser un objeto JSON.",
    "The annual budget must be a number, 0 or more.": "El presupuesto anual debe ser un número, 0 o más.",
    "'funding' must be a list of grants.": "«funding» debe ser una lista de subvenciones.",
    "Funding list: ": "Lista de financiación: ",
    "That file is too big to be a profile (the limit is 1 MB).": "Ese archivo es demasiado grande para ser un perfil (el límite es 1 MB).",
    "That file is not a valid profile: it is not readable JSON.": "Ese archivo no es un perfil válido: no es un JSON legible.",
    "That file is not a valid profile: a profile is a JSON object.": "Ese archivo no es un perfil válido: un perfil es un objeto JSON.",
    "Profiles are not saved on the server when the app runs online. Use 'Download my profile' and upload it next time.":
        "Los perfiles no se guardan en el servidor cuando la aplicación funciona en línea. Usa «Descargar mi perfil» y súbelo la próxima vez.",
    "The example profile cannot be overwritten. Save under another name.": "El perfil de ejemplo no se puede sobrescribir. Guárdalo con otro nombre.",
    "Could not save the profile ({reason}).": "No se ha podido guardar el perfil ({reason}).",
    "file error": "error de archivo",
    "Not a valid profile name.": "No es un nombre de perfil válido.",
    "Profile '{slug}' was not found.": "No se ha encontrado el perfil «{slug}».",
    "Profile '{slug}' could not be read: the file is damaged.": "No se ha podido leer el perfil «{slug}»: el archivo está dañado.",
    # --- keywords
    "not text": "no es texto",
    "empty": "vacía",
    "digit, link, email or quote": "cifra, enlace, correo o comillas",
    "too generic for the EU search": "demasiado genérica para la búsqueda de la UE",
    "too long": "demasiado larga",
    "more than 3 words": "más de 3 palabras",
    "not plain words": "no son palabras simples",
    "word from the organisation name": "palabra del nombre de la entidad",
    "duplicate": "repetida",
    "over the limit": "por encima del límite",
    "The AI answer was not in the expected format. Nothing was filled in. Try again.": "La respuesta de la IA no tenía el formato esperado. No se ha rellenado nada. Inténtalo de nuevo.",
    "The AI gave no usable keywords. Write them yourself or try again.": "La IA no ha dado palabras clave utilizables. Escríbelas tú o vuelve a intentarlo.",
    "Fill in the mission, focus areas or project idea first: the keywords come from them.": "Rellena antes la misión, las áreas de actuación o la idea de proyecto: de ahí salen las palabras clave.",
    "The AI declined to answer this request. Nothing was filled in.": "La IA ha rechazado responder a esta petición. No se ha rellenado nada.",
    # --- ranking
    "Check in the call rules: is co-funding required, and how much?": "Comprueba en las bases: ¿se exige cofinanciación y de cuánto?",
    "Check in the call rules: do you need partners or a consortium?": "Comprueba en las bases: ¿necesitas socios o un consorcio?",
    "Check in the call rules: how much can one grant be, compared with your annual budget?": "Comprueba en las bases: ¿de cuánto puede ser una ayuda, comparado con tu presupuesto anual?",
    "The AI request failed ({name}). Try again.": "La petición a la IA ha fallado ({name}). Inténtalo de nuevo.",
    "The AI answer was not in the expected format. Nothing was shown. Try again.": "La respuesta de la IA no tenía el formato esperado. No se ha mostrado nada. Inténtalo de nuevo.",
    "{n} call(s) came back without a usable ranking": "{n} convocatoria(s) han vuelto sin una clasificación utilizable",
    "No API key found. Locally: put ANTHROPIC_API_KEY in the .env file (see .env.example). Online: the app owner must add it to the app's secrets.":
        "No se ha encontrado ninguna clave de API. En local: pon ANTHROPIC_API_KEY en el archivo .env (véase .env.example). En línea: la persona responsable de la aplicación debe añadirla a los secretos de la aplicación.",
    "The API rejected the key (check ANTHROPIC_API_KEY in .env).": "La API ha rechazado la clave (revisa ANTHROPIC_API_KEY en .env).",
    "The AI service is busy (rate limit). Wait a minute and click again.": "El servicio de IA está saturado (límite de uso). Espera un minuto y vuelve a hacer clic.",
    "Could not reach the AI service. Check your internet connection and try again.": "No se ha podido acceder al servicio de IA. Comprueba tu conexión a internet e inténtalo de nuevo.",
    "The AI service had a problem. Try again in a moment.": "El servicio de IA ha tenido un problema. Inténtalo de nuevo en un momento.",
    "The AI service refused the request (400): {message}": "El servicio de IA ha rechazado la petición (400): {message}",
    "There are no open calls with an official link to rank. Run a search first.": "No hay convocatorias abiertas con enlace oficial que priorizar. Haz primero una búsqueda.",
    "The AI declined to answer this request. Nothing was shown.": "La IA ha rechazado responder a esta petición. No se ha mostrado nada.",
    "The answer was cut off (token limit): some calls are unranked.": "La respuesta se ha cortado (límite de tokens): algunas convocatorias quedan sin clasificar.",
    "The answer was incomplete: only the complete rankings are shown.": "La respuesta estaba incompleta: solo se muestran las clasificaciones completas.",
    "ignored an answer for an unknown call": "se ha ignorado una respuesta para una convocatoria desconocida",
    "{id}: no valid score, left unranked": "{id}: sin puntuación válida, queda sin clasificar",
    "Eligibility is unclear from the available text: please read the official call.": "La elegibilidad no queda clara con el texto disponible: lee la convocatoria oficial.",
    # --- drafting
    "Spanish": "castellano",
    "Catalan": "catalán",
    "English": "inglés",
    "From the call rules": "De las bases de la convocatoria",
    "About your organisation": "Sobre tu entidad",
    "Checks before submitting": "Comprobaciones antes de presentar",
    "Project summary": "Resumen del proyecto",
    "Objectives": "Objetivos",
    "Activities": "Actividades",
    "Beneficiaries and expected impact": "Personas beneficiarias e impacto esperado",
    "Timeline": "Cronograma",
    "Confirm the deadline ({date}) and the rules on the official site: this app does not submit anything.":
        "Confirma el plazo ({date}) y las bases en la web oficial: esta aplicación no presenta nada.",
    "The AI answer was not in the expected format (it may have been cut off). Nothing was shown. Try again.":
        "La respuesta de la IA no tenía el formato esperado (puede que se cortara). No se ha mostrado nada. Inténtalo de nuevo.",
    "The AI returned no usable text. Nothing was shown. Try again.": "La IA no ha devuelto ningún texto utilizable. No se ha mostrado nada. Inténtalo de nuevo.",
    "These names are not in your profile or the call: {names}. Check them.": "Estos nombres no están en tu perfil ni en la convocatoria: {names}. Compruébalos.",
    "The call lists these documents; check which ones you must submit: {documents}.": "La convocatoria enumera estos documentos; comprueba cuáles debes presentar: {documents}.",
    "Choose Spanish, Catalan or English.": "Elige castellano, catalán o inglés.",
    "This call can no longer be used ({why}). Choose another grant.": "Esta convocatoria ya no se puede usar ({why}). Elige otra subvención.",
    "The AI left the '{section}' section empty: write it yourself.": "La IA ha dejado vacío el apartado «{section}»: escríbelo tú.",
    "Possibly missing: {item}": "Posible carencia: {item}",
    "The draft seems to be written in {seen}, not {wanted}. Click 'Write draft' again (tick 'Force a new AI run') or translate it yourself.":
        "El borrador parece estar escrito en {seen}, no en {wanted}. Haz clic otra vez en «Escribir borrador» (marca «Forzar una nueva ejecución de la IA») o tradúcelo tú.",
    "The answer was cut off (token limit): check that every section is complete.": "La respuesta se ha cortado (límite de tokens): comprueba que cada apartado esté completo.",
    # --- sources
    "other programme (e.g. research)": "otro programa (p. ej. investigación)",
    "cancelled": "cancelada",
    "not competitive (direct grant)": "no competitiva (concesión directa)",
    "not for non-profits": "no es para entidades sin ánimo de lucro",
    "other region": "otra región",
    "detail unavailable": "detalle no disponible",
    "BDNS answers.": "La BDNS responde.",
    "BDNS did not answer in time.": "La BDNS no ha respondido a tiempo.",
    "BDNS did not answer in time. Try again in a moment.": "La BDNS no ha respondido a tiempo. Inténtalo de nuevo en un momento.",
    "BDNS returned an error (HTTP {status}).": "La BDNS ha devuelto un error (HTTP {status}).",
    "Could not reach BDNS or read its answer.": "No se ha podido acceder a la BDNS o leer su respuesta.",
    "Sample data file data/bdns/{name} is missing or unreadable.": "El archivo de datos de ejemplo data/bdns/{name} no existe o no se puede leer.",
    "BDNS returned an unexpected search answer.": "La BDNS ha devuelto una respuesta de búsqueda inesperada.",
    "BDNS returned an unexpected detail for call {number}.": "La BDNS ha devuelto un detalle inesperado para la convocatoria {number}.",
    "Enter at least one keyword or choose a region.": "Introduce al menos una palabra clave o elige una región.",
    "The EU portal answers.": "El portal de la UE responde.",
    "The EU portal returned an unexpected answer.": "El portal de la UE ha devuelto una respuesta inesperada.",
    "The EU portal did not answer in time.": "El portal de la UE no ha respondido a tiempo.",
    "The EU portal did not answer in time. Try again in a moment.": "El portal de la UE no ha respondido a tiempo. Inténtalo de nuevo en un momento.",
    "The EU portal returned an error (HTTP {status}).": "El portal de la UE ha devuelto un error (HTTP {status}).",
    "Could not reach the EU portal or read its answer.": "No se ha podido acceder al portal de la UE o leer su respuesta.",
    "The EU portal returned an unexpected search answer.": "El portal de la UE ha devuelto una respuesta de búsqueda inesperada.",
    "Sample data file data/eu/{name} is missing or unreadable.": "El archivo de datos de ejemplo data/eu/{name} no existe o no se puede leer.",
    "Enter at least one keyword for the EU search.": "Introduce al menos una palabra clave para la búsqueda en la UE.",
    "The call details could not be loaded again ({error}). The draft uses the short call data only.":
        "No se han podido volver a cargar los detalles de la convocatoria ({error}). El borrador usa solo los datos breves de la convocatoria.",
    "The call lists no PDF document, so the rules were not read: check them yourself.": "La convocatoria no enumera ningún documento PDF, así que no se han leído las bases: compruébalas tú.",
    "Offline mode: the rules document was not downloaded. Check the rules yourself.": "Modo sin conexión: no se ha descargado el documento de bases. Compruébalas tú.",
    "The PDF reader (pypdf) is not installed, so the rules were not read: run `pip install -r requirements.txt` or check the rules yourself.":
        "El lector de PDF (pypdf) no está instalado, así que no se han leído las bases: ejecuta `pip install -r requirements.txt` o compruébalas tú.",
    "The rules document could not be read ({error}). Check the rules yourself.": "No se ha podido leer el documento de bases ({error}). Compruébalas tú.",
    "The rules PDF has no readable text (probably a scan). Check the rules yourself.": "El PDF de las bases no tiene texto legible (probablemente es un escaneado). Compruébalas tú.",
    "Only the first {n} characters of the rules were read. Read the rest yourself.": "Solo se han leído los primeros {n} caracteres de las bases. Lee el resto tú.",
    "Offline mode: the EU conditions were not loaded. Check the call yourself.": "Modo sin conexión: no se han cargado las condiciones de la UE. Comprueba la convocatoria tú.",
    "The EU conditions could not be loaded ({error}). The draft uses the short call data only.":
        "No se han podido cargar las condiciones de la UE ({error}). El borrador usa solo los datos breves de la convocatoria.",
    "The EU portal published no conditions text for this topic. Read the call document yourself.":
        "El portal de la UE no ha publicado texto de condiciones para este tema. Lee tú el documento de la convocatoria.",
    "Only the conditions published in the portal were read, not the full call document: read the call document for objectives, expected outcomes and award criteria.":
        "Solo se han leído las condiciones publicadas en el portal, no el documento completo de la convocatoria: lee el documento para conocer los objetivos, los resultados esperados y los criterios de concesión.",
    # --- profile from a document (F4)
    "Choose a PDF first.":
        "Elige primero un PDF.",
    "from your document - check":
        "del documento - comprueba",
    "filled from your document - please review":
        "rellenado desde tu documento - revísalo",
    "**Upload a document about your NGO (PDF)**":
        "**Sube un documento sobre tu entidad (PDF)**",
    "The text of this document is sent to Claude (Anthropic) to fill the form. Don't upload confidential documents.":
        "El texto de este documento se envía a Claude (Anthropic) para rellenar el formulario. No subas documentos confidenciales.",
    "Upload a document about your NGO (PDF)":
        "Sube un documento sobre tu entidad (PDF)",
    "Replace what I already typed":
        "Sustituir lo que ya he escrito",
    "Read the document":
        "Leer el documento",
    "1 · Fill profile from a document (AI, Haiku)":
        "1 · Rellenar el perfil desde un documento (IA, Haiku)",
    "Only the first {n} characters (or {pages} pages) of the document were read.":
        "Solo se han leído los primeros {n} caracteres (o {pages} páginas) del documento.",
    "{n} sentence(s) that looked like instructions to an AI were removed from the document text. Check every field.":
        "Se han quitado del texto del documento {n} frase(s) que parecían instrucciones para una IA. Revisa todos los campos.",
    "For example an annual report (max 20 MB, the first 40 pages are read). The PDF is read in memory and never stored. Nothing is saved until you click Save or Download.":
        "Por ejemplo, una memoria anual (máx. 20 MB; se leen las 40 primeras páginas). El PDF se lee en memoria y nunca se guarda. No se guarda nada hasta que hagas clic en Guardar o Descargar.",
    "Normally only empty fields are filled; fields that already have text are left alone.":
        "Normalmente solo se rellenan los campos vacíos; los que ya tienen texto no se tocan.",
    "Sends the document text to Claude once. Nothing is sent on upload.":
        "Envía el texto del documento a Claude una vez. Al subir el archivo no se envía nada.",
    "**Filled from your document - please review:** {fields}. Nothing is saved until you click Save or Download.":
        "**Rellenado desde tu documento - revísalo:** {fields}. No se guarda nada hasta que hagas clic en Guardar o Descargar.",
    "Numbers taken from your document - check them: {fields}.":
        "Números tomados de tu documento - compruébalos: {fields}.",
    "Skipped because the field already had text: {fields}. Tick 'Replace what I already typed' to overwrite.":
        "Omitidos porque el campo ya tenía texto: {fields}. Marca «Sustituir lo que ya he escrito» para sobrescribirlos.",
    "nothing":
        "nada",
    "The file is too big (the limit is 20 MB).":
        "El archivo es demasiado grande (el límite es 20 MB).",
    "That file is not a PDF.":
        "Ese archivo no es un PDF.",
    "Little text found - please fill in the form by hand.":
        "Se ha encontrado poco texto - rellena el formulario a mano.",
    "The AI found nothing it could take from this document. Fill in the form by hand.":
        "La IA no ha encontrado nada que pueda tomar de este documento. Rellena el formulario a mano.",
    "The PDF reader (pypdf) is not installed: run `pip install -r requirements.txt`.":
        "El lector de PDF (pypdf) no está instalado: ejecuta `pip install -r requirements.txt`.",
    "The PDF could not be read (damaged or protected by a password).":
        "No se ha podido leer el PDF (dañado o protegido con contraseña).",
    "The region in the document is not one of our regions: choose it yourself.":
        "La región del documento no es una de nuestras regiones: elígela tú.",
    "A figure the AI gave ({field}) is not in the document and was dropped.":
        "Una cifra que dio la IA ({field}) no figura en el documento y se ha descartado.",
    "The budget in your document is in another currency ({currency}) - please enter it in euros.":
        "El presupuesto de tu documento está en otra moneda ({currency}): introdúcelo en euros.",
    "your gap": "tu necesidad de financiación",
    "the amount you are seeking": "la cantidad que buscas",
    "your whole gap": "toda tu necesidad de financiación",
    "the whole amount you are seeking": "toda la cantidad que buscas",
    "EU calls usually need partners from several countries, and you said you do not want partners.":
        "Las convocatorias de la UE suelen requerir socios de varios países, y has indicado que no quieres socios.",
    "The call seems to need partners or a consortium, and you said you do not want partners.":
        "La convocatoria parece requerir socios o un consorcio y has indicado que no quieres socios.",
    # --- funding needs (F5)
    "Running costs":
        "Gastos de funcionamiento",
    "Yes":
        "Sí",
    "Maybe":
        "Quizá",
    "No":
        "No",
    "Amount you are looking for (€)":
        "Cantidad que buscas (€)",
    "Open to partners or a consortium?":
        "¿Abierta a socios o a un consorcio?",
    "Note (optional)":
        "Nota (opcional)",
    "**What funding are you looking for?**":
        "**¿Qué financiación buscas?**",
    "A short note, for example the project in one line or what the money is for.":
        "Una nota breve, por ejemplo el proyecto en una línea o para qué es el dinero.",
    # --- Iteration 1: trust
    "Focus areas": "Áreas de actuación",
    "Annual budget, or the amount you are looking for": "Presupuesto anual o la cantidad que buscas",
    "Loan": "Préstamo",
    "Prize": "Premio",
    "Guarantee": "Garantía",
    "Other aid instrument": "Otro instrumento de ayuda",
    "**Funding instrument:** {instrument}": "**Instrumento de financiación:** {instrument}",
    "(unnamed profile)": "(perfil sin nombre)",
    "Developer view": "Vista de desarrollador",
    "Shows technical details: AI model, tokens, cost per run, spending limits and the Costs tab.":
        "Muestra detalles técnicos: modelo de IA, tokens, coste por ejecución, límites de gasto y la pestaña Costes.",
    "**How do you want to start?**": "**¿Cómo quieres empezar?**",
    "**Fill in the form yourself**": "**Rellena el formulario tú mismo/a**",
    "Type your answers in the fields below. To search and rank you need at least the mission, the region, the focus areas and a budget or the amount you are looking for.":
        "Escribe tus respuestas en los campos de abajo. Para buscar y ordenar necesitas al menos la misión, la región, las áreas de actuación y un presupuesto o la cantidad que buscas.",
    "Continue with a saved profile": "Continuar con un perfil guardado",
    "Before you search or rank, please fill in:": "Antes de buscar u ordenar, rellena:",
    "Go to 2 · Funding needs": "Ir a 2 · Necesidades de financiación",
    "‹ Back": "‹ Atrás",
    "Next ›": "Siguiente ›",
    "Go to 1 · Profile": "Ir a 1 · Perfil",
    "Your profile changed since these results - run again to update.":
        "Tu perfil ha cambiado desde estos resultados: ejecútalo de nuevo para actualizarlos.",
    "Results for: **{name}**": "Resultados para: **{name}**",
    # --- Iteration 2: funding needs step
    "These choices are sent to Claude with the rest of the profile when you rank or draft. They help judge which calls fit. The need is the amount you ask for; your annual budget is used only if you give no amount.":
        "Estas opciones se envían a Claude junto con el resto del perfil cuando priorizas o redactas. Ayudan a juzgar qué convocatorias encajan. La necesidad es la cantidad que pides; tu presupuesto anual solo se usa si no indicas ninguna cantidad.",
    "Date you need the money by":
        "Fecha en la que necesitas el dinero",
    "Optional. Grant money arrives months after the deadline: the apply-by date is this date minus the lead time below.":
        "Opcional. El dinero de las ayudas llega meses después del plazo: la fecha límite para solicitar es esta fecha menos el plazo de cobro de abajo.",
    "The date you need the money by is not a valid date (use YYYY-MM-DD).":
        "La fecha en la que necesitas el dinero no es una fecha válida (usa AAAA-MM-DD).",
    # --- Iteration 2: gap fix
    "Enter the amount you are looking for (or your annual budget) to calculate the funding gap.":
        "Introduce la cantidad que buscas (o tu presupuesto anual) para calcular la necesidad de financiación.",
    "You need about {need}. Add the date you need the money by to see when to apply.":
        "Necesitas unos {need}. Añade la fecha en la que necesitas el dinero para ver cuándo solicitar.",
    "You need about {need} by {date}. That is too soon for a public grant: the money usually arrives about {months} months after the deadline. Look at the faster routes below.":
        "Necesitas unos {need} para el {date}. Es demasiado pronto para una subvención pública: el dinero suele llegar unos {months} meses después del plazo. Mira las vías más rápidas de abajo.",
    "You need about {need} by {date}: apply by {apply_by}.":
        "Necesitas unos {need} para el {date}: solicita antes del {apply_by}.",
    "Donations: a campaign to individuals, companies or your own members and volunteers.":
        "Donaciones: una campaña dirigida a particulares, empresas o a tus propios socios y voluntarios.",
    "Emergency philanthropy: emergency or rapid-response funds of foundations (they decide faster than public calls).":
        "Filantropía de emergencia: fondos de emergencia o de respuesta rápida de fundaciones (deciden más rápido que las convocatorias públicas).",
    "Bridge financing: a short-term loan or credit line that you repay when a confirmed grant is paid.":
        "Financiación puente: un préstamo o línea de crédito a corto plazo que devuelves cuando se cobra una ayuda confirmada.",
    "No funding gap in the next 12 months, but funding falls short from {date}, sooner than a grant pays out ({months} months after the deadline). See the faster routes below.":
        "No hay necesidad de financiación en los próximos 12 meses, pero la financiación no alcanza desde el {date}, antes de lo que tarda en cobrarse una ayuda ({months} meses después del plazo). Mira las vías más rápidas de abajo.",
    "You need about {need}, and your current funding is already short. A public grant pays out about {months} months after the deadline, so look at the faster routes below.":
        "Necesitas unos {need} y tu financiación actual ya no alcanza. Una subvención pública se cobra unos {months} meses después del plazo, así que mira las vías más rápidas de abajo.",
    "amount you are looking for":
        "cantidad que buscas",
    "Used only when you give no amount above: then the gap is your annual budget minus this funding.":
        "Solo se usa si no indicas ninguna cantidad arriba: entonces la necesidad es tu presupuesto anual menos esta financiación.",
    "Grant money arrives months after the deadline. The apply-by date is the date you need the money by (or, without one, the date your money runs out) minus this lead time.":
        "El dinero de las ayudas llega meses después del plazo. La fecha límite para solicitar es la fecha en la que necesitas el dinero (o, sin ella, la fecha en que se acaba tu dinero) menos este plazo.",
    "Too soon for a grant":
        "Demasiado pronto para una ayuda",
    "Amount you need":
        "Cantidad que necesitas",
    "Need by":
        "Necesario para",
    "- Need = the amount you are looking for: **€{gap}**. Funding you already have is not subtracted, because you asked for a specific amount.":
        "- Necesidad = la cantidad que buscas: **{gap} €**. La financiación que ya tienes no se resta, porque pides una cantidad concreta.",
    "- Date you need the money by: **{date}**":
        "- Fecha en la que necesitas el dinero: **{date}**",
    "**too soon: the date would already be in the past**":
        "**demasiado pronto: la fecha ya habría pasado**",
    " Your need date is closer than the lead time, so a public grant alone will probably not arrive in time.":
        " Tu fecha de necesidad es más cercana que el plazo de cobro, así que una subvención pública por sí sola probablemente no llegará a tiempo.",
    # --- gap fit
    "Add the date you need the money by (step 2) to see how this call fits in time.":
        "Añade la fecha en la que necesitas el dinero (paso 2) para ver cómo encaja esta convocatoria en el tiempo.",
    "Fill in your funding needs (step 2) to see how this call fits in time.":
        "Rellena tus necesidades de financiación (paso 2) para ver cómo encaja esta convocatoria en el tiempo.",
    # --- Iteration 2: uses and exact co-funding
    "total project budget":
        "presupuesto total del proyecto",
    "co-funding you can contribute":
        "cofinanciación que puedes aportar",
    "The {what} must be a number, 0 or more.":
        "La {what} debe ser un número, 0 o más.",
    "Loans and credit lines from ethical banks or public lending bodies.":
        "Préstamos y líneas de crédito de banca ética u organismos públicos de crédito.",
    "Corporate sponsorship and company partnerships.":
        "Patrocinio empresarial y alianzas con empresas.",
    "Impact investment (for projects that earn some income).":
        "Inversión de impacto (para proyectos que generan algún ingreso).",
    "Crowdfunding and regular individual donations.":
        "Micromecenazgo y donaciones periódicas de particulares.",
    "Private foundations and their own calls.":
        "Fundaciones privadas y sus propias convocatorias.",
    "Staff and salaries":
        "Personal y salarios",
    "Equipment":
        "Equipamiento",
    "Programme activities":
        "Actividades del programa",
    "Research and innovation":
        "Investigación e innovación",
    "Training":
        "Formación",
    "Emergency":
        "Emergencia",
    "What will the money be used for?":
        "¿Para qué se usará el dinero?",
    "This app searches public grants and subsidies. For loans, sponsorship or impact investment, see Other funding routes.":
        "Esta aplicación busca subvenciones y ayudas públicas. Para préstamos, patrocinio o inversión de impacto, mira Otras vías de financiación.",
    "**Co-funding**":
        "**Cofinanciación**",
    "Total project budget (€)":
        "Presupuesto total del proyecto (€)",
    "Co-funding you can contribute (€)":
        "Cofinanciación que puedes aportar (€)",
    "Co-funding share of the project":
        "Parte de cofinanciación del proyecto",
    "Choose one or more":
        "Elige una o varias",
    "Optional. Leave 0 to use your annual budget.":
        "Opcional. Deja 0 para usar tu presupuesto anual.",
    "The whole cost of the project, including the part you ask for.":
        "El coste total del proyecto, incluida la parte que pides.",
    "Money you already have or will put in yourself (own funds, other grants). 0 if none.":
        "Dinero que ya tienes o que pondrás tú (fondos propios, otras ayudas). 0 si no hay.",
    "Other funding routes":
        "Otras vías de financiación",
    "The amount you ask for plus your co-funding ({plan}) is {diff} less than the total project budget: part of the project is not financed yet.":
        "La cantidad que pides más tu cofinanciación ({plan}) es {diff} menor que el presupuesto total del proyecto: una parte del proyecto aún no está financiada.",
    "The amount you ask for plus your co-funding ({plan}) is more than the total project budget ({budget}): check the figures.":
        "La cantidad que pides más tu cofinanciación ({plan}) es mayor que el presupuesto total del proyecto ({budget}): revisa las cifras.",
    "Enter the total project budget to see the co-funding share.":
        "Introduce el presupuesto total del proyecto para ver la parte de cofinanciación.",
    "This app only covers public grants and subsidies. Other routes to look at:":
        "Esta aplicación solo cubre subvenciones y ayudas públicas. Otras vías que puedes mirar:",
    "The call seems to require co-funding, and you did not enter any co-funding you can contribute: check how much is required.":
        "La convocatoria parece exigir cofinanciación y no has indicado ninguna que puedas aportar: comprueba cuánto se exige.",
    # --- Batch 3.1: location
    "Usually only for organisations based in {town}.":
        "Normalmente solo para entidades con sede en {town}.",
    "Province(s)":
        "Provincia(s)",
    "Optional. Calls for other provinces go to a collapsed list ('Probably not for you'); national and community-wide calls stay.":
        "Opcional. Las convocatorias de otras provincias van a una lista plegada («Probablemente no son para ti»); las estatales y las de toda la comunidad se mantienen.",
    "Municipality (optional)":
        "Municipio (opcional)",
    "Town-council calls for another municipality go to the same collapsed list.":
        "Las convocatorias de ayuntamientos de otro municipio van a la misma lista plegada.",
    "Probably not for you (other province) ({n})":
        "Probablemente no son para ti (otra provincia) ({n})",
    "These calls are for a province or a municipality other than yours. They are not sent to the AI.":
        "Estas convocatorias son de una provincia o un municipio distinto del tuyo. No se envían a la IA.",
    # --- Batch 3.2
    "{n} searches were run (Spanish + Catalan)":
        "Se hicieron {n} búsqueda(s) (castellano + catalán)",
    # --- Batch 3.3
    "Eligible":
        "Elegible",
    "Unverified":
        "Sin verificar",
    "Ineligible":
        "No elegible",
    "High":
        "Alta",
    "Medium":
        "Media",
    "Low":
        "Baja",
    "**Relevance (AI)**":
        "**Relevancia temática (IA)**",
    "Blocking requirement:":
        "Requisito que bloquea:",
    "**Next step:** {step}":
        "**Siguiente paso:** {step}",
    "AI fit score: {score}/100":
        "Puntuación de encaje de la IA: {score}/100",
    # --- Batch 3.4-3.6
    "**No strong match found for your profile.**":
        "**No se ha encontrado ninguna coincidencia fuerte con tu perfil.**",
    "Split the project into smaller parts: smaller calls may fit one part.":
        "Divide el proyecto en partes más pequeñas: convocatorias más pequeñas pueden encajar con una parte.",
    "For urgent needs: donations or emergency philanthropy are faster than public calls.":
        "Para necesidades urgentes: las donaciones o la filantropía de emergencia son más rápidas que las convocatorias públicas.",
    "Prepare now for the next edition of calls that are already closed.":
        "Prepárate ya para la próxima edición de las convocatorias que ya han cerrado.",
    "**This app cannot help you present facts about your organisation that are not true.**":
        "**Esta aplicación no puede ayudarte a presentar datos falsos sobre tu entidad.**",
    "What the AI noticed: {reason}":
        "Lo que ha detectado la IA: {reason}",
    "Legitimate alternatives:":
        "Alternativas legítimas:",
    "Partner with an established organisation that can apply, or be the lead, with you as a partner.":
        "Asóciate con una entidad consolidada que pueda presentarse, o ser la líder, contigo como socia.",
    "Look for calls meant for new organisations (many calls accept recently created associations).":
        "Busca convocatorias pensadas para entidades nuevas (muchas aceptan asociaciones recién creadas).",
    "Describe what you really have: your team's own experience, pilots and partners, truthfully.":
        "Describe lo que realmente tienes: la experiencia de tu equipo, pilotos y socios, con veracidad.",
    # --- Batch 4.1
    "Year founded":
        "Año de fundación",
    "Optional (0 = not set). Many calls ask for a minimum number of years of activity.":
        "Opcional (0 = sin indicar). Muchas convocatorias piden un mínimo de años de actividad.",
    "The year founded must be a year between {low} and {high}.":
        "El año de fundación debe ser un año entre {low} y {high}.",
    # --- Batch 4.2
    "4 · Check eligibility in the rules (AI, Haiku)":
        "4 · Comprobar requisitos en las bases (IA, Haiku)",
    "(the AI's quote was not found in the rules text, so nothing is claimed)":
        "(la cita de la IA no aparece en el texto de las bases, así que no se afirma nada)",
    "**Eligibility in the call rules**":
        "**Requisitos según las bases de la convocatoria**",
    "Check eligibility in the call rules":
        "Comprobar requisitos en las bases",
    "Reading the call rules…":
        "Leyendo las bases de las convocatorias…",
    "Years of operation":
        "Años de actividad",
    "Co-funding and partners":
        "Cofinanciación y socios",
    "The rules document could not be read: only the short call data was used.":
        "No se pudo leer el documento de bases: solo se usaron los datos breves de la convocatoria.",
    "No rules text is available for this call.":
        "No hay texto de bases disponible para esta convocatoria.",
    # --- Batch 4.3
    "Not relevant":
        "No es relevante",
    "Your shortlist ({n})":
        "Tu lista de favoritas ({n})",
    "Remove from shortlist":
        "Quitar de favoritas",
    "Save to shortlist":
        "Guardar en favoritas",
    "Keeps this call in your shortlist, which you can reach from the Draft step.":
        "Guarda esta convocatoria en tu lista de favoritas, a la que puedes acceder desde el paso Borrador.",
    "Hides this call from the list. You can undo it.":
        "Oculta esta convocatoria de la lista. Puedes deshacerlo.",
    "Draft this one":
        "Redactar esta",
    "Marked not relevant ({n})":
        "Marcadas como no relevantes ({n})",
    "Undo":
        "Deshacer",
    "Deadline (checked in code)":
        "Plazo (comprobado por la aplicación)",
    # --- batch 5
    "Sends your mission, beneficiaries, focus areas, project idea, what the money is for and the amount you are looking for to Claude (not the name, annual budget or funding table). Fills both keyword boxes with topic words; you can edit them before searching.":
        "Envía a Claude tu misión, beneficiarios, áreas de actuación, idea de proyecto, para qué es el dinero y la cantidad que buscas (no el nombre, el presupuesto anual ni la tabla de financiación). Rellena las dos casillas de palabras clave con temas; puedes editarlas antes de buscar.",
    "Source: {name}":
        "Fuente: {name}",
    "BDNS (Spanish national grants database)":
        "BDNS (base de datos nacional de subvenciones)",
    "**Call budget (all applicants)**":
        "**Presupuesto de la convocatoria (todos los solicitantes)**",
    "Only 1 open call matched your profile. The app does not add unrelated calls to fill the list.":
        "Solo 1 convocatoria abierta coincide con tu perfil. La aplicación no añade convocatorias sin relación para rellenar la lista.",
    "Only {n} open calls matched your profile. The app does not add unrelated calls to fill the list.":
        "Solo {n} convocatorias abiertas coinciden con tu perfil. La aplicación no añade convocatorias sin relación para rellenar la lista.",
    "Developer view: open calls by source: BDNS {b}, EU portal {e}.":
        "Vista de desarrollo: convocatorias abiertas por fuente: BDNS {b}, portal de la UE {e}.",
    "Developer view: calls sent to the AI by source: BDNS {b}, EU portal {e}.":
        "Vista de desarrollo: convocatorias enviadas a la IA por fuente: BDNS {b}, portal de la UE {e}.",
    "EU calls from NGO programmes that match none of your keywords ({n})":
        "Convocatorias de la UE de programas para ONG que no coinciden con ninguna de tus palabras clave ({n})",
    "Not sent to the AI: nothing links them to your keywords.":
        "No se envían a la IA: nada las relaciona con tus palabras clave.",
    "**Not searched by this app, check yourself:**":
        "**Esta aplicación no los busca, compruébalo tú:**",
    "There are potential matches below: their eligibility is not verified yet.":
        "Más abajo hay coincidencias potenciales: aún no se ha verificado si cumples los requisitos.",
    "Strong matches ({n})":
        "Coincidencias fuertes ({n})",
    "Relevant to your project and no known blocker.":
        "Relevantes para tu proyecto y sin impedimento conocido.",
    "Potential matches ({n})":
        "Coincidencias potenciales ({n})",
    "No single call is confirmed to cover the {need} you need. Plan to combine sources: more than one grant, a private foundation, your own co-funding.":
        "No se ha confirmado que ninguna convocatoria cubra por sí sola los {need} que necesitas. Planifica combinar fuentes: más de una subvención, una fundación privada, tu propia cofinanciación.",
    "Not recommended ({n})":
        "No recomendadas ({n})",
    "Ineligible according to the rules, issued in another part of Spain, off-topic or far too small for what you need. They are kept here so you can see why; they cannot be chosen.":
        "No elegibles según las bases, convocadas en otra parte de España, sin relación con tu proyecto o demasiado pequeñas para lo que necesitas. Se muestran para que veas el motivo; no se pueden elegir.",
    "Not recommended:":
        "No recomendada:",
    "Issued by a public body in another part of Spain: only for organisations based there":
        "Convocada por un organismo público de otra parte de España: solo para entidades con sede allí",
    "Ineligible according to the call rules":
        "No elegible según las bases de la convocatoria",
    "Off-topic: no direct link to your mission or project":
        "Fuera de tema: sin relación directa con tu misión o proyecto",
    "Out of financial reach: this call can cover less than {share} of what you need":
        "Fuera de alcance económico: esta convocatoria puede cubrir menos del {share} de lo que necesitas",
    "**{title}** is now marked Not recommended: {why}. Choose another call in **4 · Rank**.":
        "**{title}** está ahora como No recomendada: {why}. Elige otra convocatoria en **4 · Priorizar**.",
    "**Link to your project:** {link}":
        "**Relación con tu proyecto:** {link}",
    "max per applicant {amount}":
        "máximo por solicitante {amount}",
    "The rules document is long: only the sections on who can apply, requirements, amounts, eligible costs and partners were read.":
        "El documento de bases es largo: solo se leyeron las secciones sobre quién puede solicitar, requisitos, importes, gastos subvencionables y socios.",
    "To check eligibility, only your legal form, location, year founded, co-funding, partner preference, what the money is for and the amount are sent to Claude (Anthropic), with the relevant parts of the call's rules text. Not your name, mission or budget.":
        "Para comprobar los requisitos solo se envían a Claude (Anthropic) tu forma jurídica, ubicación, año de fundación, cofinanciación, preferencia sobre socios, para qué es el dinero y la cantidad, junto con las partes relevantes del texto de las bases. No se envían tu nombre, misión ni presupuesto.",
    "Reads the rules of the {n} best calls and checks seven points, each with a quote from the rules.":
        "Lee las bases de las {n} mejores convocatorias y comprueba siete puntos, cada uno con una cita de las bases.",
    "Max per applicant: {max} (read from the rules).":
        "Máximo por solicitante: {max} (leído en las bases).",
    "Max per applicant: {max} (read from the rules). You need {need}: this call can cover at most {share}.":
        "Máximo por solicitante: {max} (leído en las bases). Necesitas {need}: esta convocatoria puede cubrir como máximo el {share}.",
    "Max per applicant: {max} (read from the rules). Enough for {what} ({gap}).":
        "Máximo por solicitante: {max} (leído en las bases). Suficiente para {what} ({gap}).",
    "Smaller than what you need: could cover part of it. The whole budget of this call ({total}, shared by all applicants) is smaller than {what} ({gap}). At most {share} of it could be covered, even if one applicant got the whole budget.":
        "Menor de lo que necesitas: podría cubrir una parte. El presupuesto total de esta convocatoria ({total}, compartido entre todas las solicitudes) es menor que {what} ({gap}). Se podría cubrir como máximo el {share}, aunque un solo solicitante se llevara todo el presupuesto.",
    "The rules document could not be read.":
        "No se pudo leer el documento de bases.",
    "Not found in the document: the section on {section}.":
        "No encontrado en el documento: la sección sobre {section}.",
    "The relevant section was read but does not say.":
        "Se leyó la sección relevante pero no lo indica.",
    "The only amount found is the total budget of the call (all applicants), not a maximum per applicant.":
        "El único importe encontrado es el presupuesto total de la convocatoria (todos los solicitantes), no un máximo por solicitante.",
    "Enter the amount you are looking for (step 2) to compare it with the maximum.":
        "Indica la cantidad que buscas (paso 2) para compararla con el máximo.",
    "Registered location":
        "Domicilio social",
    "Where the project runs":
        "Dónde se ejecuta el proyecto",
    "Maximum grant per applicant":
        "Importe máximo por solicitante",
    "Eligible costs":
        "Gastos subvencionables",
    "who can apply (beneficiaries)":
        "quién puede solicitar (beneficiarios)",
    "requirements":
        "requisitos",
    "amounts and maximum grant":
        "importes y subvención máxima",
    "eligible costs":
        "gastos subvencionables",
    "partners and co-funding":
        "socios y cofinanciación",
    "ESF+ (European Social Fund Plus): employment, training and social inclusion. It is managed by the regional government and the Ministry of Labour, so look at their calls.":
        "ESF+ (Fondo Social Europeo Plus): empleo, formación e inclusión social. Lo gestionan el gobierno autonómico y el Ministerio de Trabajo: mira sus convocatorias.",
    "LIFE (EU programme): nature, biodiversity and climate projects.":
        "LIFE (programa de la UE): proyectos de naturaleza, biodiversidad y clima.",
    "EMFAF (European Maritime, Fisheries and Aquaculture Fund): sea, coast and fishing communities.":
        "EMFAF (Fondo Europeo Marítimo, de Pesca y de Acuicultura): mar, costa y comunidades pesqueras.",
    "Horizon Europe: research and innovation (usually needs a consortium of several countries).":
        "Horizonte Europa: investigación e innovación (suele exigir un consorcio de varios países).",
    "Erasmus+ (EU programme): education, training, youth and sport projects.":
        "Erasmus+ (programa de la UE): proyectos de educación, formación, juventud y deporte.",
    "CERV (EU Citizens, Equality, Rights and Values) and AMIF (migration and integration): rights, equality and integration projects.":
        "CERV (Ciudadanos, Igualdad, Derechos y Valores, UE) y AMIF (migración e integración): proyectos de derechos, igualdad e integración.",
    "IRPF 0.7% social programmes (Spain): grants funded by the income-tax allocation, convened every year by the Ministry of Social Rights and by your regional government.":
        "Programas sociales del IRPF 0,7 % (España): subvenciones financiadas con la asignación tributaria, convocadas cada año por el Ministerio de Derechos Sociales y por tu gobierno autonómico.",
    "For buildings and equipment (investment): few public calls pay for construction. Look at the investment lines of your regional and provincial government and at foundations with capital programmes, and check that construction or equipment is an eligible cost.":
        "Para edificios y equipamiento (inversión): pocas convocatorias públicas pagan obras. Mira las líneas de inversión de tu gobierno autonómico y provincial y las fundaciones con programas de capital, y comprueba que las obras o el equipamiento sean un gasto subvencionable.",
    "For salaries and running costs: IRPF 0.7% programmes and many private foundations fund core costs; most project calls do not.":
        "Para sueldos y gastos de funcionamiento: los programas del IRPF 0,7 % y muchas fundaciones privadas financian costes estructurales; la mayoría de convocatorias de proyectos, no.",
    "Private foundations in your field, for example Fundación ONCE (disability), Fundación \"la Caixa\" (social and educational projects) or Fundación Adecco (employment).":
        "Fundaciones privadas de tu ámbito, por ejemplo Fundación ONCE (discapacidad), Fundación \"la Caixa\" (proyectos sociales y educativos) o Fundación Adecco (empleo).",
    "Combine sources: a smaller grant, a foundation, your own co-funding and sponsorship can add up to the amount you need.":
        "Combina fuentes: una subvención más pequeña, una fundación, tu propia cofinanciación y patrocinios pueden sumar la cantidad que necesitas.",
    # --- batch 5 follow-up
    "Relevant to your project, but something is still unverified or doubtful (see \"To check\" on each card): check it before you decide.":
        "Relevantes para tu proyecto, pero algo sigue sin verificar o es dudoso (mira \"A comprobar\" en cada tarjeta): compruébalo antes de decidir.",
    "**To check:**":
        "**A comprobar:**",
    "Possibly ineligible (from the call summary, not confirmed): {why}":
        "Posiblemente no elegible (según el resumen de la convocatoria, sin confirmar): {why}",
    "Possibly ineligible (from the call summary, not confirmed): read the rules":
        "Posiblemente no elegible (según el resumen de la convocatoria, sin confirmar): lee las bases",
    "Requirement to check: {req}":
        "Requisito a comprobar: {req}",
    "Town-council call: usually only for organisations based in that town":
        "Convocatoria municipal: normalmente solo para entidades con sede en ese municipio",
    "This call may not cover the whole amount you need":
        "Esta convocatoria puede no cubrir toda la cantidad que necesitas",
    "Closes very soon: little time to prepare":
        "Cierra muy pronto: poco tiempo para prepararla",
    "Needs co-funding or partners: check that you can offer them":
        "Exige cofinanciación o socios: comprueba que puedes aportarlos",
    "for universities, schools or training providers":
        "para universidades, escuelas o centros de formación",
    "remembrance (history and memory projects)":
        "memoria (proyectos de historia y memoria)",
    "One call per region ({n} regional variants, same rules and deadline): {regions}. Open the official page for each region.":
        "Una convocatoria por región ({n} variantes regionales, mismas bases y plazo): {regions}. Abre la página oficial de cada región.",
}
