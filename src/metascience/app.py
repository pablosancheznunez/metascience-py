"""metascience studio: the package with a web interface, for people who do not program.

Start it with ``metascience app`` (needs ``pip install "metascience[app]"``).
The studio follows four steps, Import, Explore, Analyse and Export, and
records every step as Python code, so an analysis made with the mouse can be
saved, shared and run again as a script.
"""

from __future__ import annotations

import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

import altair as alt
import pandas as pd
import streamlit as st

import metascience as ms
from metascience.examples import example_works
from metascience.studio import charts
from metascience.studio.exports import (
    flat,
    load_project,
    network_zip,
    save_project,
    script,
    to_bibtex,
    to_excel,
    to_ris,
)
from metascience.studio.methods import methods_text
from metascience.studio.recipes import RECIPES, results_pack, run_recipe
from metascience.studio.theme import CSS, altair_theme

st.set_page_config(page_title="metascience studio", page_icon=":material/grid_on:", layout="wide")
st.markdown(CSS, unsafe_allow_html=True)
alt.theme.register("metascience", enable=True)(altair_theme)  # type: ignore[arg-type]

STATE: dict[str, Any] = {"lang": "en", "works": None, "code": [], "results": {}, "label": "", "cache": {}}
for key, value in STATE.items():
    if key not in st.session_state:
        st.session_state[key] = value if not isinstance(value, (list, dict)) else type(value)()
S = st.session_state


def T(es: str, en: str) -> str:
    """Text in the language chosen in the sidebar."""
    return es if S.lang == "es" else en


def record(line: str) -> None:
    """Add a line to the Python code of the session (once)."""
    if line not in S.code:
        S.code.append(line)


def load(works: pd.DataFrame, label: str, code: list[str]) -> None:
    """Make ``works`` the data of the session, replacing any earlier one."""
    S.works, S.label, S.results, S.cache = works, label, {}, {}
    S.notice = S.pop("failed", None)  # why these data could not be completed, if so
    S.code = list(code)


def compute(name: str, code: str, fn: Callable[[], Any]) -> Any:
    """Run an analysis once per data and settings, keep its tables for export and record its code."""
    if code not in S.cache:
        S.cache[code] = fn()
    result = S.cache[code]
    if isinstance(result, (pd.DataFrame, pd.Series)):
        S.results[name] = result
    record(code)
    about(code, result)
    return result


def about(code: str, result: Any = None) -> None:
    """Explain a result: what it measures, a sentence to report it, its limits and what to watch in these data."""
    from metascience.paper import warnings as data_warnings
    from metascience.studio.explain import EXPLAIN, MEASURE, function_of

    fn = function_of(code)
    e = EXPLAIN.get(fn or "")
    notes: list[str] = []
    if isinstance(result, pd.DataFrame | pd.Series) and len(result):
        try:
            notes = data_warnings(result, S.lang, measure=MEASURE.get(fn or ""))
        except Exception:  # a warning must never break the page
            notes = []
    if e is None and not notes:
        return
    with st.popover(T("Qué significa y cómo contarlo", "What it means and how to report it"), icon=":material/help:"):
        if e is not None:
            st.markdown(f"**{e.get('title', S.lang)}.** {e.get('what', S.lang)}")
            st.markdown(f"**{T('En el artículo', 'In the paper')}:** {e.get('report', S.lang)}")
            st.markdown(f"**{T('Limitaciones', 'Limitations')}:** {e.get('limits', S.lang)}")
        for note in notes:
            st.warning(note, icon=":material/warning:")


def table(df: pd.DataFrame | pd.Series, height: int | None = None) -> None:
    df = flat(df)
    floats = df.select_dtypes("float").columns
    df[floats] = df[floats].round(4)
    if height:
        st.dataframe(df, hide_index=True, height=height)
    else:
        st.dataframe(df, hide_index=True)


def pick_columns(frame: pd.DataFrame, roles: list[Any]) -> dict[str, str | None] | None:
    """Ask which column of someone's spreadsheet is which; return the choice, or None while a required one is missing."""
    from metascience.columns import apply_columns, guess_columns

    guesses = guess_columns(frame, roles)
    st.markdown(T("**¿Qué columna es cada cosa?** Lo he adivinado por los nombres y los valores; corrígelo si hace falta.",
                  "**Which column is which?** Guessed from the names and values; correct it if needed."))  # fmt: skip
    none = T("(ninguna)", "(none)")
    options = [none, *map(str, frame.columns)]
    mapping: dict[str, str | None] = {}
    cells = st.columns(3)
    for k, role in enumerate(roles):
        guess = guesses.get(role.name)
        label = T(*role.description).split(". ")[0].rstrip(".") + (" *" if role.required else "")
        choice = cells[k % 3].selectbox(label, options, index=options.index(guess) if guess in options else 0,
                                        key=f"column:{role.name}", help=T(*role.description))  # fmt: skip
        mapping[role.name] = None if choice == none else choice
    chosen = [r.name for r in roles if mapping[r.name]]
    if chosen:
        st.caption(T("Así se leerán las primeras filas:", "This is how the first rows will be read:"))
        st.dataframe(apply_columns(frame.head(5), mapping)[chosen], hide_index=True)
    missing = [T(*r.description).split(". ")[0].rstrip(".") for r in roles if r.required and not mapping[r.name]]
    if missing:
        st.warning(T("Falta indicar: ", "Still needed: ") + ", ".join(missing))
        return None
    return mapping


def pick_entities(kind: str, label: str) -> dict[str, str]:
    """Let someone type part of a name and choose journals, institutions or topics from OpenAlex; return id -> name."""
    chosen: dict[str, str] = S.cache.setdefault(f"chosen:{kind}", {})
    text = st.text_input(label, key=f"q:{kind}", placeholder=T("Escribe parte del nombre…", "Type part of the name…"))
    found: dict[str, str] = {}
    if len(text.strip()) >= 2:
        key = f"suggest:{kind}:{text.strip().lower()}"
        if key not in S.cache:
            try:
                S.cache[key] = ms.suggest(kind, text)
            except Exception as e:  # noqa: BLE001
                st.caption(f"OpenAlex: {e}")
        for row in S.cache.get(key, pd.DataFrame()).itertuples():
            hint = str(row.hint or "")
            hint = hint if len(hint) <= 50 else hint[:49] + "…"
            found[row.id] = f"{row.name} ({hint}, {row.works:,} {T('obras', 'works')})" if hint else str(row.name)
    names = {**chosen, **found}
    picked = st.multiselect(T("Elegidos", "Chosen"), list(names), default=list(chosen),
                            format_func=lambda i: names.get(i, i), label_visibility="collapsed",
                            placeholder=T("Elige de la lista", "Choose from the list"),
                            key=f"pick:{kind}:{'|'.join(names)}")  # new suggestions, new widget  # fmt: skip
    chosen.clear()
    chosen.update({i: names[i].split(" (")[0] for i in picked})
    return chosen


def search_filters(kinds: tuple[str, ...]) -> dict[str, str]:
    """The OpenAlex filters of the journals, institutions and topics chosen with :func:`pick_entities`."""
    out: dict[str, str] = {}
    for kind in kinds:
        ids = list(S.cache.get(f"chosen:{kind}", {}))
        if ids:
            out[ms.openalex.SUGGEST_KINDS[kind]] = "|".join(ids)
    return out


def has(*columns: str) -> bool:
    works = S.works
    return works is not None and all(c in works.columns for c in columns)


def reference_section() -> None:
    """Show which reference tables are in use and let the person update them, without a new release."""
    with st.expander(T("Datos de referencia", "Reference data")):
        info = ms.catalog_info()
        dates = info.loc[info["source"] == "updated", "retrieved"].dropna()
        newest = str(dates.max())[:10]
        st.caption(
            T("Las tablas que usa metascience: las frases torturadas que delatan textos fabricados.", "The tables metascience uses: tortured phrases that give away fabricated texts.")
            + " "
            + (
                T(f"Actualizadas el {newest}.", f"Updated on {newest}.")
                if len(dates)
                else T("Son las que vinieron con el programa.", "They are the ones that came with the program.")
            )
        )
        if st.button(T("Actualizar", "Update"), key="reference_update"):
            with st.spinner(T("Descargando las tablas…", "Downloading the tables…")):
                S.reference = ms.update_catalogs()["status"].tolist()
            if "updated" in S.reference:
                S.cache = {}
            st.rerun()
        if len(dates) and st.button(T("Volver a las originales", "Go back to the originals"), key="reference_reset"):
            ms.reset_catalogs()
            S.cache, S.reference = {}, None
            st.rerun()
        status = S.get("reference")
        if not status:
            return
        if any("differ" in s for s in status):
            st.warning(T("Las tablas nuevas necesitan una versión más reciente de metascience: abre otra vez el instalador.",
                         "The new tables need a newer version of metascience: run the installer again."))
        elif any(s.startswith("not updated") for s in status):
            st.warning(T("No se han podido descargar todas las tablas. Las que tenías siguen en uso; prueba más tarde.",
                         "Not every table could be downloaded. The ones you had are still in use; try again later."))
        elif "updated" in status:
            st.success(T("Tablas actualizadas.", "Tables updated."))
        else:
            st.success(T("Ya tenías las últimas.", "You already had the latest."))


def reference_note() -> str:
    """Return the paragraph of the methods that says which updated tables were used (empty if none)."""
    info = ms.catalog_info()
    info = info[info["source"] == "updated"]
    if info.empty:
        return ""
    rows = info[["catalog", "retrieved", "sha256"]].astype(str).to_numpy().tolist()
    names = "; ".join(f"{name} ({day[:10]}, SHA-256 {digest[:12]})" for name, day, digest in rows)
    title = T("Datos de referencia", "Reference data")
    text = T("Tablas de referencia de metascience actualizadas: ", "Updated reference tables of metascience: ")
    return f"\n\n## {title}\n\n{text}{names}.\n"


def not_read(error: Exception) -> None:
    """Say that a file could not be read."""
    st.error(T(f"No se pudo leer: {error}", f"Could not read it: {error}"))


def source_failed(where: str, error: Exception) -> None:
    """Say that a source did not answer and that the rest still works."""
    st.error(f"{where}: {error}")
    st.info(T(
        "Lo que ya tenías sigue aquí. Puede ser un fallo pasajero de esta fuente: prueba dentro de un rato o usa otra.",
        "What you already had is still here. This source may be down for a while: try again later or use another one.",
    ))  # fmt: skip


# -- sidebar ---------------------------------------------------------------------------------------

with st.sidebar:
    st.title("metascience studio")
    S.lang = {"Español": "es", "English": "en"}[
        st.selectbox("Language · Idioma", ["English", "Español"], index=0 if S.lang == "en" else 1) or "English"
    ]
    steps = [T("1 · Importar", "1 · Import"), T("2 · Explorar", "2 · Explore"),
             T("3 · Analizar", "3 · Analyse"), T("4 · Exportar", "4 · Export")]  # fmt: skip
    step = steps.index(st.radio(T("Paso", "Step"), steps, label_visibility="collapsed") or steps[0])
    if S.works is not None:
        st.success(T(f"{len(S.works):,} obras cargadas", f"{len(S.works):,} works loaded"))
        st.caption(S.label)
        if S.get("notice"):
            st.warning(T("OpenAlex no respondía y los datos se han cargado sin completar. Lee el archivo más tarde para "
                         "añadir acceso abierto, impacto y autores.",
                         "OpenAlex did not answer, so the data were loaded without completing them. Read the file again "
                         "later to add open access, impact and authors."))  # fmt: skip
            st.caption(S.notice)
    else:
        st.info(T("Empieza importando datos.", "Start by importing data."))
    st.divider()
    reference_section()
    st.caption(T("Cita: ", "Cite: ") + ms.cite())


# -- 1. import -------------------------------------------------------------------------------------


def dois_in(text: str) -> list[str]:
    """Return the DOIs of a text file: one per line, or the ``doi`` column of a CSV."""
    lines = [x.strip() for x in text.splitlines() if x.strip()]
    if lines and "doi" in [c.strip().strip('"').lower() for c in lines[0].split(",")]:
        import io

        table = pd.read_csv(io.StringIO(text), dtype=str)
        column = next(c for c in table.columns if c.strip().lower() == "doi")
        return table[column].dropna().str.strip().tolist()
    return [x for x in lines if "10." in x]


def complete(exported: pd.DataFrame) -> tuple[pd.DataFrame, bool]:
    """Complete records with OpenAlex; if it does not answer, return them as they are, and False."""
    try:
        with st.spinner(T("Buscando en OpenAlex…", "Looking up OpenAlex…")):
            return ms.enrich(exported, include_references=True), True
    except Exception as e:  # noqa: BLE001
        S.failed = str(e)
        return exported, False


def own_spreadsheet() -> None:
    """Read someone's own list of publications, with the columns they name."""
    from metascience.columns import read_spreadsheet, template
    from metascience.studio.roles import ROLES

    st.caption(T("Una tabla tuya en Excel, CSV, JSON o Parquet, una fila por publicación. Con DOI se completa con "
                 "OpenAlex y se pueden calcular todos los indicadores.",
                 "A table of yours in Excel, CSV, JSON or Parquet, one row per publication. With DOIs it is "
                 "completed with OpenAlex and every indicator can be computed."))  # fmt: skip
    st.download_button(T("Plantilla vacía (Excel)", "Empty template (Excel)"), template(ROLES, S.lang),
                       "metascience_template.xlsx")  # fmt: skip
    upload = st.file_uploader(T("Tu hoja de cálculo", "Your spreadsheet"),
                              type=["xlsx", "xls", "csv", "tsv", "txt", "json", "jsonl", "parquet"])  # fmt: skip
    if upload is None:
        return
    try:
        frame = read_spreadsheet(upload.getvalue(), upload.name)
    except Exception as e:  # noqa: BLE001
        not_read(e)
        return
    mapping = pick_columns(frame, ROLES)
    if mapping is None:
        return
    enrich = st.checkbox(T("Completar con OpenAlex por DOI (recomendado)", "Complete with OpenAlex by DOI (recommended)"),
                         value=bool(mapping.get("doi")), disabled=not mapping.get("doi"))  # fmt: skip
    if not st.button(T("Leer", "Read"), type="primary"):
        return
    columns = {column: role for role, column in mapping.items() if column and column != role}
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / upload.name
        path.write_bytes(upload.getvalue())
        try:
            exported = ms.read_spreadsheet(path, columns)
        except Exception as e:  # noqa: BLE001
            not_read(e)
            return
    code = [f"exported = ms.read_spreadsheet({upload.name!r}, columns={columns!r})"]
    works = exported
    if enrich:
        works, enrich = complete(exported)
    if enrich:
        code.append("works = ms.enrich(exported, include_references=True)")
        works = works[works["matched"]].reset_index(drop=True)
        code.append('works = works[works["matched"]].reset_index(drop=True)')
    else:
        works = exported
        code.append("works = exported")
    load(works, upload.name, code)
    st.rerun()


def page_import() -> None:
    st.header(T("Importar datos", "Import data"))
    st.write(T(
        "Elige de dónde vienen las publicaciones. Todo lo que hagas se guarda como código Python, "
        "que puedes descargar en el paso 4.",
        "Choose where the publications come from. Everything you do is recorded as Python code, "
        "which you can download in step 4.",
    ))  # fmt: skip
    options = [
        T("Datos de ejemplo", "Example data"),
        T("Buscar en OpenAlex", "Search OpenAlex"),
        T("Institución o país", "Institution or country"),
        T("Archivos (WoS, Scopus, PubMed, bibliometrix…)", "Files (WoS, Scopus, PubMed, bibliometrix…)"),
        T("Lista de DOI", "List of DOIs"),
        T("Abrir un proyecto", "Open a project"),
    ]
    source = options.index(st.radio(T("Origen", "Source"), options, horizontal=True) or options[0])

    if source == 0:
        st.write(T(
            "500 artículos sobre fábricas de artículos (*paper mills*) y frases torturadas, 2015-2025, "
            "de OpenAlex. Son los más citados, no una muestra: sirven para aprender.",
            "500 articles on paper mills and tortured phrases, 2015-2025, from OpenAlex. They are the "
            "most cited, not a sample: use them to learn.",
        ))  # fmt: skip
        if st.button(T("Cargar el ejemplo", "Load the example"), type="primary"):
            load(example_works(), T("Ejemplo: paper mills", "Example: paper mills"),
                 ["works = ms.example_works()"])  # fmt: skip
            st.rerun()

    elif source in (1, 2):
        if source == 1:
            with st.expander(T("Acotar por revista, institución o tema (opcional)",
                               "Narrow by journal, institution or topic (optional)")):  # fmt: skip
                pick_entities("sources", T("Revistas", "Journals"))
                pick_entities("institutions", T("Instituciones", "Institutions"))
                pick_entities("topics", T("Temas", "Topics"))
            kinds: tuple[str, ...] = ("sources", "institutions", "topics")
        else:
            pick_entities("institutions", T("Institución (escribe parte del nombre)", "Institution (type part of the name)"))
            kinds = ("institutions",)
        with st.form("openalex"):
            search = ror = country = ""
            if source == 1:
                search = st.text_input(
                    T("Palabras en título y resumen", "Words in title and abstract"),
                    placeholder='"paper mill" OR "tortured phrases"',
                    help=T("Usa comillas para frases y AND, OR, NOT.", "Quote phrases; use AND, OR, NOT."),
                )
            else:
                ror = st.text_input(T("…o su ROR", "…or its ROR id"), help="https://ror.org")
                country = st.text_input(T("…o códigos de país (ES, MX, PT…)", "…or country codes (ES, MX, PT…)"),
                                        help=T("Separados por comas: cualquiera de ellos.",
                                               "Separated by commas: any of them."))  # fmt: skip
            c1, c2, c3 = st.columns(3)
            start = c1.number_input(T("Desde", "From"), 1900, 2100, 2015)
            end = c2.number_input(T("Hasta", "To"), 1900, 2100, 2025)
            kind = c3.selectbox(T("Tipo", "Type"), ["article", "any", "review", "book-chapter", "preprint"])
            c4, c5 = st.columns(2)
            limit = c4.number_input(T("Máximo de obras", "Maximum works"), 100, 200_000, 2000, step=500)
            sample = c5.checkbox(T("Muestra aleatoria en vez de las más citadas", "Random sample instead of the most cited"))  # noqa: E501
            refs = st.checkbox(T("Incluir referencias (cocitación, historiógrafo…)",
                                 "Include references (co-citation, historiograph…)"), value=True)  # fmt: skip
            abstracts = st.checkbox(T("Incluir resúmenes (frases torturadas)", "Include abstracts (tortured phrases)"))  # noqa: E501
            go = st.form_submit_button(T("Descargar", "Download"), type="primary")
        if go:
            args: dict[str, Any] = {"years": (int(start), int(end))}
            if kind != "any":
                args["types"] = kind
            if search:
                args["search"] = search
            if ror:
                args["ror"] = ror
            filters = search_filters(kinds)
            codes = "|".join(c.strip().upper() for c in country.replace(";", ",").split(",") if c.strip())
            if codes:
                filters["authorships.institutions.country_code"] = codes
            if filters:
                args["filters"] = filters
            if not (search or ror or filters):
                st.error(T("Escribe una búsqueda o elige una institución, revista, tema o país.",
                           "Give a search or choose an institution, journal, topic or country."))  # fmt: skip
                return
            args["sample" if sample else "max_works"] = int(limit)
            if refs:
                args["include_references"] = True
            if abstracts:
                args["include_abstracts"] = True
            with st.spinner(T("Descargando de OpenAlex…", "Downloading from OpenAlex…")):
                try:
                    works = ms.fetch_works(**args)
                except Exception as e:  # noqa: BLE001
                    source_failed("OpenAlex", e)
                    return
            call = ", ".join(f"{k}={v!r}" for k, v in args.items())
            named = [n for k in kinds for n in S.cache.get(f"chosen:{k}", {}).values()]
            load(works, search or ror or ", ".join(named) or codes, [f"works = ms.fetch_works({call})"])
            st.rerun()

    elif source == 3:
        own = st.radio(T("Tipo de archivo", "Kind of file"),
                       [T("Exportación de una base de datos", "Export from a database"),
                        T("Mi propia hoja de cálculo", "My own spreadsheet")], horizontal=True) != T(
            "Exportación de una base de datos", "Export from a database")  # fmt: skip
        if own:
            own_spreadsheet()
            return
        files = st.file_uploader(
            T("Exportaciones: Web of Science (texto plano o pestañas), Scopus, Dimensions o Lens (CSV), "
              "PubMed (formato PubMed/MEDLINE, .nbib o .txt) o la tabla M de bibliometrix (CSV o Excel)",
              "Exports: Web of Science (plain text or tab-delimited), Scopus, Dimensions or Lens (CSV), "
              "PubMed (PubMed/MEDLINE format, .nbib or .txt) or bibliometrix's M table (CSV or Excel)"),
            accept_multiple_files=True,
        )  # fmt: skip
        enrich = st.checkbox(
            T("Completar con OpenAlex por DOI (recomendado: acceso abierto, impacto, autores…)",
              "Complete with OpenAlex by DOI (recommended: open access, impact, authors…)"),
            value=True,
        )  # fmt: skip
        if files and st.button(T("Leer", "Read"), type="primary"):
            with tempfile.TemporaryDirectory() as tmp:
                paths = []
                for f in files:
                    p = Path(tmp) / f.name
                    p.write_bytes(f.getvalue())
                    paths.append(p)
                try:
                    exported = ms.read_exports(paths)
                except Exception as e:  # noqa: BLE001
                    not_read(e)
                    return
                names = [f.name for f in files]
                code = [f"exported = ms.read_exports({names!r})"]
                works = exported
                if enrich:
                    works, enrich = complete(exported)
                if enrich:
                    code.append("works = ms.enrich(exported, include_references=True)")
                report = ms.import_report(paths)
                flow = ms.import_flow(paths, works if enrich else None)
            code += [f"import_report = ms.import_report({names!r})",
                     f"import_flow = ms.import_flow({names!r}{', works' if enrich else ''})"]  # fmt: skip
            if enrich:
                works = works[works["matched"]].reset_index(drop=True)
                code.append('works = works[works["matched"]].reset_index(drop=True)')
            else:
                works = exported
                code.append("works = exported")
            load(works, ", ".join(names), code)
            S.results.update({"import_report": report, "import_flow": flow})
            st.rerun()

    elif source == 4:
        text = st.text_area(T("Un DOI por línea", "One DOI per line"), height=180)
        up = st.file_uploader(
            T("…o un archivo de DOI (dois.txt de scicomm studio, o un CSV con una columna doi)",
              "…or a file of DOIs (dois.txt from scicomm studio, or a CSV with a doi column)"),
            type=["txt", "csv"],
        )  # fmt: skip
        dois = [d.strip() for d in text.splitlines() if d.strip()]
        if up is not None:
            dois += dois_in(up.getvalue().decode("utf-8-sig", errors="replace"))
        dois = list(dict.fromkeys(dois))
        if dois and st.button(T("Buscar", "Look up"), type="primary"):
            with st.spinner(T("Buscando en OpenAlex…", "Looking up OpenAlex…")):
                try:
                    works = ms.enrich(pd.DataFrame({"doi": dois}), include_references=True)
                except Exception as e:  # noqa: BLE001
                    source_failed("OpenAlex", e)
                    return
            found = works[works["matched"]].reset_index(drop=True)
            if found.empty:
                st.error(T("OpenAlex no tiene ninguno de esos DOI.", "OpenAlex has none of those DOIs."))
                return
            if len(found) < len(works):
                st.warning(T(f"{len(works) - len(found)} DOI no encontrados.", f"{len(works) - len(found)} DOIs not found."))  # noqa: E501
            load(found, T(f"{len(found)} DOI", f"{len(found)} DOIs"),
                 [f"works = ms.enrich(pd.DataFrame({{'doi': {dois!r}}}), include_references=True)",
                  'works = works[works["matched"]].reset_index(drop=True)'])  # fmt: skip
            st.rerun()

    else:
        up = st.file_uploader(T("Proyecto (.metascience.zip)", "Project (.metascience.zip)"), type="zip")
        if up is not None and st.button(T("Abrir", "Open"), type="primary"):
            try:
                works, code, meta = load_project(up.getvalue())
            except Exception:  # noqa: BLE001
                st.error(T("Este archivo no es un proyecto de metascience.", "This file is not a metascience project."))
                return
            load(works, up.name, code)
            S.label = meta.get("settings", {}).get("label", up.name)
            st.rerun()


# -- 2. explore ------------------------------------------------------------------------------------


def page_explore() -> None:
    works = S.works
    dated = "year" in works and works["year"].notna().any()
    st.header(T("Explorar", "Explore"))
    c = st.columns(5)
    c[0].metric(T("Obras", "Works"), f"{len(works):,}")
    if dated:
        lo, hi = int(works["year"].min()), int(works["year"].max())
        c[1].metric(T("Años", "Years"), f"{lo}–{hi % 100:02d}" if hi // 100 == lo // 100 else f"{lo}–{hi}")
    if "source" in works:
        c[2].metric(T("Fuentes", "Sources"), f"{works['source'].nunique():,}")
    if "author_ids" in works:
        n_authors = len({a for v in works["author_ids"] for a in ms.mapping._items(v)})
        c[3].metric(T("Autores", "Authors"), f"{n_authors:,}")
    if "cited_by_count" in works:
        c[4].metric(T("Citas", "Citations"), f"{int(works['cited_by_count'].sum()):,}")
    if dated:
        st.altair_chart(charts.per_year(works, T("Obras por año", "Works per year")), width="stretch")

    st.subheader(T("Filtrar", "Filter"))
    f1, f2, f3 = st.columns(3)
    words = f1.text_input(T("Palabras en el título", "Words in the title"))
    years = None
    if "year" in works and works["year"].nunique() > 1:
        lo, hi = int(works["year"].min()), int(works["year"].max())
        years = f2.slider(T("Años", "Years"), lo, hi, (lo, hi))
    types = None
    if "type" in works:
        all_types = sorted(works["type"].dropna().unique())
        types = f3.multiselect(T("Tipos", "Types"), all_types, default=all_types)
    mask = pd.Series(True, index=works.index)
    conditions = []
    if words:
        mask &= works["title"].fillna("").str.contains(words, case=False, regex=False)
        conditions.append(f'works["title"].fillna("").str.contains({words!r}, case=False, regex=False)')
    if years and (years[0], years[1]) != (int(works["year"].min()), int(works["year"].max())):
        mask &= works["year"].between(*years)
        conditions.append(f'works["year"].between({years[0]}, {years[1]})')
    if types is not None and len(types) < works["type"].nunique():
        mask &= works["type"].isin(types)
        conditions.append(f'works["type"].isin({types!r})')
    st.caption(T(f"{int(mask.sum()):,} de {len(works):,} obras", f"{int(mask.sum()):,} of {len(works):,} works"))
    if conditions and mask.any() and st.button(T("Analizar solo estas obras", "Analyse only these works")):
        kept = works[mask].reset_index(drop=True)
        kept.attrs = works.attrs
        code = S.code + [f"works = works[{' & '.join(f'({c})' for c in conditions)}].reset_index(drop=True)"]
        load(kept, S.label + T(" (filtrado)", " (filtered)"), code)
        st.rerun()
    cols = [c for c in ("title", "year", "source", "author_names", "cited_by_count", "doi", "oa_status")
            if c in works]  # fmt: skip
    table(works.loc[mask, cols], height=420)

    if has("doi", "title"):
        st.subheader(T("Calidad de los metadatos", "Metadata quality"))
        st.caption(T("Revísalo antes de analizar: los indicadores valen lo que valen los datos.",
                     "Check this first: indicators are only as good as the metadata."))  # fmt: skip
        try:
            table(compute("quality", "quality = ms.quality_report(works)", lambda: ms.quality_report(S.works)))
        except KeyError:
            st.info(T("Faltan columnas para este informe.", "Columns needed for this report are missing."))


# -- 3. analyse ------------------------------------------------------------------------------------


def need(*columns: str) -> bool:
    if has(*columns):
        return True
    st.info(T(f"Hace falta: {', '.join(columns)}. Importa desde OpenAlex o completa con OpenAlex.",
              f"Needs: {', '.join(columns)}. Import from OpenAlex or complete with OpenAlex."))  # fmt: skip
    return False


def tab_production() -> None:
    works = S.works
    left, right = st.columns(2)
    for col, label, box in (("source", T("Fuentes", "Sources"), left),
                            ("author_names", T("Autores", "Authors"), right),
                            ("keywords", T("Palabras clave", "Keywords"), left),
                            ("countries", T("Países", "Countries"), right)):  # fmt: skip
        if col in works:
            var = f"top_{col}"
            f = compute(var, f'{var} = ms.frequencies(works, "{col}", top=20)',
                        lambda col=col: ms.frequencies(S.works, col, top=20))  # type: ignore[misc]  # fmt: skip
            box.altair_chart(charts.bars(f, "item", "n", label), width="stretch")
    if need("source"):
        st.subheader(T("Ley de Bradford: el núcleo de fuentes", "Bradford's law: the core sources"))
        b = compute("bradford", "bradford = ms.bradford(works)", lambda: ms.bradford(S.works))
        st.altair_chart(charts.bradford_curve(b), width="stretch")
        table(b[b["zone"] == b["zone"].min()].head(30))
    if has("author_ids"):
        st.subheader(T("Ley de Lotka: productividad de autores", "Lotka's law: author productivity"))
        lk = compute("lotka", "lotka = ms.lotka(works)", lambda: ms.lotka(S.works))
        st.altair_chart(charts.lotka_plot(lk), width="stretch")
        beta = lk.attrs.get("beta")
        if beta and pd.notna(beta):
            st.caption(f"β = {beta:.2f}")


def tab_open_access() -> None:
    if not need("oa_status", "year"):
        return
    oa = compute("oa_by_year", 'oa_by_year = ms.oa_breakdown(works, by="year")',
                 lambda: ms.oa_breakdown(S.works, by="year"))  # fmt: skip
    st.altair_chart(charts.oa_by_year(oa, T("Acceso abierto por año", "Open access per year")),
                    width="stretch")  # fmt: skip
    table(compute("oa_rate", 'oa_rate = ms.oa_rate(works, by="year", ci=True)',
                  lambda: ms.oa_rate(S.works, by="year", ci=True)))  # fmt: skip
    c1, c2 = st.columns(2)
    if has("license"):
        c1.write(T("**Licencias**", "**Licences**"))
        with c1:
            table(compute("licences", "licences = ms.license_breakdown(works)",
                          lambda: ms.license_breakdown(S.works)).head(10))  # fmt: skip
    if has("apc_paid_usd"):
        c2.write(T("**Cargos por publicación (APC, estimados)**", "**Article processing charges (estimates)**"))
        with c2:
            table(compute("apc", 'apc = ms.apc_summary(works, by="year")',
                          lambda: ms.apc_summary(S.works, by="year")))  # fmt: skip


def tab_impact() -> None:
    if has("fwci", "top_10_percent", "top_1_percent", "year"):
        st.write(T("**Impacto normalizado por campo (FWCI: 1 = media mundial)**",
                   "**Field-normalised impact (FWCI: 1 = world average)**"))  # fmt: skip
        table(compute("impact", 'impact = ms.impact_summary(works, by="year")',
                      lambda: ms.impact_summary(S.works, by="year")))  # fmt: skip
    if need("referenced_works"):
        st.subheader(T("Lo más citado dentro del conjunto", "Most cited within the set"))
        lc = compute("local_citations", "local_citations = ms.local_citations(works)",
                     lambda: ms.local_citations(S.works))  # fmt: skip
        table(lc.head(25))
        st.subheader(T("Historiógrafo: citas entre las obras clave", "Historiograph: citations among key works"))
        top = st.slider(T("Obras clave", "Key works"), 10, 60, 30, key="hist_top")
        h = compute("historiograph", f"historiograph = ms.historiograph(works, top={top})",
                    lambda: ms.historiograph(S.works, top=top))  # fmt: skip
        table(h)


def tab_collaboration() -> None:
    if has("n_countries", "n_institutions", "n_authors", "year"):
        table(compute("collaboration_summary", 'collaboration_summary = ms.collaboration_summary(works, by="year")',
                      lambda: ms.collaboration_summary(S.works, by="year")))  # fmt: skip
    levels = {T("Países", "Countries"): "countries", T("Instituciones", "Institutions"): "institutions",
              T("Autores", "Authors"): "author_names"}  # fmt: skip
    choice = st.radio(T("Red de colaboración entre", "Collaboration network of"), list(levels), horizontal=True)
    level = levels[choice or next(iter(levels))]
    column = {"countries": "countries", "institutions": "institution_ids", "author_names": "author_names"}[level]
    if not need(column):
        return
    top = st.slider(T("Nodos", "Nodes"), 10, 150, 50, key="collab_top")
    var = f"collaboration_{level}"
    edges = compute(var, f'{var} = ms.collaboration(works, "{level}", top={top})',
                    lambda: ms.collaboration(S.works, level, top=top))  # fmt: skip
    groups = compute(f"{var}_clusters", f"{var}_clusters = ms.clusters({var})", lambda: ms.clusters(edges))
    st.altair_chart(charts.network(edges, groups), width="stretch")


def tab_themes() -> None:
    options = [c for c in ("keywords", "topic", "subfield") if c in S.works]
    if not options:
        need("keywords")
        return
    c1, c2, c3 = st.columns(3)
    column = c1.selectbox(T("Términos", "Terms"), options) or options[0]
    min_count = c2.number_input(T("Frecuencia mínima", "Minimum frequency"), 1, 50, 2)
    resolution = c3.slider(T("Resolución (más = más temas)", "Resolution (more = more themes)"), 0.5, 2.0, 1.0, 0.1)
    st.subheader(T("Mapa temático", "Thematic map"))
    tm = compute(
        "thematic_map",
        f'thematic_map = ms.thematic_map(works, "{column}", min_count={min_count}, resolution={resolution})',
        lambda: ms.thematic_map(S.works, column, min_count=min_count, resolution=resolution),
    )
    if len(tm):
        quadrants = {"motor": "motor", "niche": "nicho", "basic": "básico",
                     "emerging or declining": "emergente o en declive"}  # fmt: skip
        view = tm.assign(quadrant=tm["quadrant"].map(quadrants)) if S.lang == "es" else tm
        st.altair_chart(
            charts.thematic(view, x_title=T("centralidad (relevancia)", "centrality (relevance)"),
                            y_title=T("densidad (desarrollo)", "density (development)"),
                            legend=T("cuadrante", "quadrant")),
            width="stretch",
        )  # fmt: skip
        st.caption(T(
            "Arriba a la derecha, temas motores; arriba a la izquierda, nicho; abajo a la izquierda, "
            "emergentes o en declive; abajo a la derecha, básicos.",
            "Top right: motor themes; top left: niche; bottom left: emerging or declining; bottom right: basic.",
        ))  # fmt: skip
        table(tm.drop(columns=["items"], errors="ignore"))
    st.subheader(T("Red de co-palabras", "Co-word network"))
    top = st.slider(T("Términos", "Terms"), 20, 200, 60, key="cooc_top")
    edges = compute("cooccurrence",
                    f'cooccurrence = ms.cooccurrence(works, "{column}", top={top}, normalise="association")',
                    lambda: ms.cooccurrence(S.works, column, top=top, normalise="association"))  # fmt: skip
    groups = compute("cooccurrence_clusters", "cooccurrence_clusters = ms.clusters(cooccurrence)",
                     lambda: ms.clusters(edges))  # fmt: skip
    st.altair_chart(charts.network(edges, groups), width="stretch")
    three_fields_section()
    if has("year"):
        st.subheader(T("Evolución temática", "Thematic evolution"))
        text = st.text_input(T("Años de corte (separados por comas)", "Cut years (comma separated)"), "2019, 2022")
        try:
            cuts = [int(x) for x in text.replace(";", ",").split(",") if x.strip()]
        except ValueError:
            st.error(T("Escribe años, por ejemplo 2019, 2022", "Write years, e.g. 2019, 2022"))
            return
        if cuts:
            maps, flows = compute(
                "thematic_evolution",
                f'maps, flows = ms.thematic_evolution(works, {cuts}, "{column}")',
                lambda: ms.thematic_evolution(S.works, cuts, column),
            )
            S.results["thematic_evolution"] = flows
            for period, themes in maps.items():
                S.results[f"themes_{period}"] = themes
            table(flows.drop(columns=["items"], errors="ignore"))


def three_fields_section() -> None:
    """The three-field plot: who writes about what, and where."""
    from metascience.studio.figures import FIELD_NAMES, three_field_figure

    options = [f for f in FIELD_NAMES if f in S.works]
    if len(options) < 3:
        return
    st.subheader(T("Gráfico de tres campos", "Three-field plot"))
    names = {f: FIELD_NAMES[f][0 if S.lang == "es" else 1] for f in options}
    defaults = [f for f in ("author_names", "keywords", "source") if f in options] or options[:3]
    c1, c2, c3, c4 = st.columns(4)
    picked = [c.selectbox(T(f"Columna {i + 1}", f"Column {i + 1}"), options, index=options.index(d),
                          format_func=lambda f: names.get(f, f), key=f"tf{i}") or d
              for i, (c, d) in enumerate(zip((c1, c2, c3), defaults, strict=False))]  # fmt: skip
    top = c4.number_input(T("Elementos por columna", "Items per column"), 5, 30, 12, key="tf_top")
    if len(set(picked)) < len(picked):
        st.info(T("Elige tres campos distintos.", "Choose three different fields."))
        return
    links = compute("three_fields", f"three_fields = ms.three_fields(works, {tuple(picked)!r}, top={top})",
                    lambda: ms.three_fields(S.works, tuple(picked), top=top))  # fmt: skip
    key = f"three_fields_figure:{tuple(picked)}:{top}:{S.lang}"
    if key not in S.cache:
        S.cache[key] = three_field_figure(links, title=T("Gráfico de tres campos", "Three-field plot"), lang=S.lang)
    figure = S.cache[key]
    if figure is None:
        st.info(T("No hay vínculos entre esos campos.", "No links between those fields."))
        return
    st.image(figure.png)
    f1, f2 = st.columns(2)
    f1.download_button(T("Figura (PNG)", "Figure (PNG)"), figure.png, "three_fields.png", key="tf_png")
    f2.download_button(T("Figura (SVG)", "Figure (SVG)"), figure.svg, "three_fields.svg", key="tf_svg")


def tab_citations() -> None:
    if not need("referenced_works", "openalex_id"):
        return
    kinds = [T("Cocitación (la base intelectual)", "Co-citation (intellectual base)"),
             T("Acoplamiento (el frente de investigación)", "Coupling (research front)")]  # fmt: skip
    if kinds.index(st.radio(T("Red", "Network"), kinds, horizontal=True) or kinds[0]) == 0:
        top = st.slider(T("Obras citadas", "Cited works"), 20, 200, 60, key="cocit_top")
        edges = compute("cocitation", f'cocitation = ms.cocitation(works, top={top}, normalise="association")',
                        lambda: ms.cocitation(S.works, top=top, normalise="association"))  # fmt: skip
        name = "cocitation"
    else:
        edges = compute("coupling", "coupling = ms.coupling(works, min_weight=2)",
                        lambda: ms.coupling(S.works, min_weight=2))  # fmt: skip
        name = "coupling"
    if edges.empty:
        st.info(T("No hay enlaces con estos ajustes.", "No links with these settings."))
        return
    groups = compute(f"{name}_clusters", f"{name}_clusters = ms.clusters({name})", lambda: ms.clusters(edges))
    st.altair_chart(charts.network(edges, groups), width="stretch")


def tab_integrity() -> None:
    if has("is_retracted", "year", "n_authors_orcid", "has_funder"):
        table(compute("integrity", 'integrity = ms.integrity_summary(works, by="year")',
                      lambda: ms.integrity_summary(S.works, by="year")))  # fmt: skip
    st.subheader(T("Cribado forense", "Forensic screen"))
    st.caption(T(
        "Señales para revisar a mano, no pruebas de mala conducta: cada una tiene explicaciones inocentes.",
        "Signals for human review, not findings of misconduct: each has innocent explanations.",
    ))  # fmt: skip
    if need("openalex_id"):
        screen = compute("forensic_screen", "forensic_screen = ms.forensic_screen(works)",
                         lambda: ms.forensic_screen(S.works))  # fmt: skip
        st.markdown(
            '<span class="ms-signal">'
            + T(f"{len(screen)} obras con alguna señal", f"{len(screen)} works with some signal")
            + "</span>",
            unsafe_allow_html=True,
        )
        table(screen)


def ready_question() -> None:
    """One click runs every analysis that answers a research question."""
    st.subheader(T("Responder una pregunta", "Answer a question"))
    recipes = {T(*r.title): r for r in RECIPES.values()}
    recipe = recipes[st.selectbox(T("Pregunta", "Question"), list(recipes), key="recipe") or next(iter(recipes))]
    st.caption(T(*recipe.question))
    key = f"recipe:{recipe.id}"
    if st.button(T("Responder", "Answer"), type="primary"):
        with st.spinner(T("Calculando…", "Computing…")):
            S.cache[key] = run_recipe(recipe, S.works)
    if key not in S.cache:
        return
    results, skipped = S.cache[key]
    for step in recipe.steps:
        if step.name in results:
            record(step.code)
            if isinstance(results[step.name], (pd.DataFrame, pd.Series)):
                S.results[step.name] = results[step.name]
    st.success(T(
        f"Hecho: {len(results)} análisis. Cada uno tiene su pestaña abajo; aquí puedes descargarlos juntos.",
        f"Done: {len(results)} analyses. Each has its tab below; here you can download them together.",
    ))  # fmt: skip
    if skipped:
        st.caption(T("Sin datos para: ", "No data for: ") + ", ".join(T(*s.heading) for s in skipped))
    for step in recipe.steps:
        if step.name in results:
            with st.expander(T(*step.heading)):
                value = results[step.name]
                about(step.code, value)
                if len(value):
                    table(value, height=300)
                else:
                    st.caption(T("Nada que señalar con estos datos.", "Nothing to report with these data."))
    packed = f"{key}:pack:{S.lang}"
    if packed not in S.cache:
        with st.spinner(T("Escribiendo el borrador del artículo…", "Writing the paper draft…")):
            S.cache[packed] = results_pack(recipe, S.works, results, S.code, lang=S.lang, skipped=skipped)
    st.download_button(T("Descargar la respuesta (informe, tablas, código, métodos y borrador en Word)",
                         "Download the answer (report, tables, code, methods and Word draft)"),
                       S.cache[packed], f"{recipe.id}.zip", key="recipe_pack")  # fmt: skip
    st.divider()


def page_analyse() -> None:
    st.header(T("Analizar", "Analyse"))
    ready_question()
    names = [T("Producción", "Production"), T("Acceso abierto", "Open access"), T("Impacto", "Impact"),
             T("Colaboración", "Collaboration"), T("Temas", "Themes"), T("Citas", "Citations"),
             T("Integridad", "Integrity")]  # fmt: skip
    pages = [tab_production, tab_open_access, tab_impact, tab_collaboration, tab_themes, tab_citations,
             tab_integrity]  # fmt: skip
    for tab, page in zip(st.tabs(names), pages, strict=True):
        with tab:
            page()


# -- 4. export -------------------------------------------------------------------------------------


def gathering_section() -> None:
    """How the records were gathered: the per-database report and a PRISMA-style flow diagram."""
    flow = S.results.get("import_flow")
    if not isinstance(flow, pd.DataFrame):
        return
    from metascience.paper import flow_figure

    st.subheader(T("Cómo se reunieron los registros", "How the records were gathered"))
    databases = {"wos": "Web of Science", "scopus": "Scopus", "pubmed": "PubMed", "dimensions": "Dimensions",
                 "lens": "Lens", "bibliometrix": "bibliometrix", "spreadsheet": T("hoja propia", "own spreadsheet")}
    report = S.results.get("import_report")
    if isinstance(report, pd.DataFrame):
        heads = {"file": T("archivo", "file"), "database": T("base de datos", "database"),
                 "records": T("registros", "records"), "with_doi": T("con DOI", "with DOI"),
                 "duplicates_within": T("repetidos en el archivo", "repeated in the file"),
                 "shared": T("también en otro archivo", "also in another file"),
                 "only_here": T("solo en este", "only here")}
        table(report.assign(database=report["database"].map(lambda d: databases.get(d, d))).rename(columns=heads))
    n = flow.set_index("step")["n"]
    per_db = [s.removeprefix("identified: ") for s in flow["step"] if s.startswith("identified: ")]
    sources = "; ".join(f"{databases.get(s.split(' (')[0], s.split(' (')[0])} {int(n['identified: ' + s])}"
                        for s in per_db)  # fmt: skip
    steps = [(T("Registros identificados", "Records identified") + f"\n{sources}", int(n["identified"])),
             (T("Registros tras quitar duplicados", "Records after removing duplicates"), int(n["unique records"]))]
    removed = {0: (T("Duplicados eliminados", "Duplicates removed"), int(n["duplicates removed"]))}
    if "found in OpenAlex" in n:
        steps.append((T("Registros encontrados en OpenAlex y analizados", "Records found in OpenAlex and analysed"),
                      int(n["found in OpenAlex"])))
        removed[1] = (T("No encontrados en OpenAlex", "Not found in OpenAlex"), int(n["not found in OpenAlex"]))
    figure = flow_figure(steps, removed, title=T("Diagrama de flujo", "Flow diagram"), lang=S.lang)
    st.image(figure.png, width=560)
    f1, f2 = st.columns(2)
    f1.download_button(T("Diagrama (PNG)", "Diagram (PNG)"), figure.png, "flow_diagram.png")
    f2.download_button(T("Diagrama (SVG)", "Diagram (SVG)"), figure.svg, "flow_diagram.svg")


def paper_section(name: str, n: int) -> None:
    """The Word draft of the paper and its figures, written on request (it takes a few seconds)."""
    st.subheader(T("Borrador del artículo", "Paper draft"))
    st.write(T(
        "Un documento de Word con el método y sus referencias, una frase, una tabla APA y una figura para cada "
        "resultado, las limitaciones y la disponibilidad de datos. Ábrelo, corrígelo y escribe lo que falta.",
        "A Word document with the method and its references, a sentence, an APA table and a figure for each "
        "result, the limitations and the data availability statement. Open it, correct it and write what is missing.",
    ))  # fmt: skip
    tables = [v for v in S.results.values() if isinstance(v, pd.DataFrame | pd.Series)]
    if not tables:
        st.caption(T("Calcula algún análisis en el paso 3 para tener resultados que contar.",
                     "Run an analysis in step 3 to have results to report."))  # fmt: skip
        return
    title = st.text_input(T("Título provisional", "Working title"), S.label or "", key="paper_title")
    key = f"paper:{S.lang}:{title}:{len(S.code)}:{','.join(S.results)}"
    if key not in S.cache and st.button(T("Escribir el borrador", "Write the draft"), type="primary"):
        from metascience.studio.draft import figures_zip, paper_draft

        with st.spinner(T("Escribiendo el borrador, las tablas y las figuras…", "Writing the draft, tables and figures…")):
            S.cache[key] = (
                paper_draft(S.results, S.code, n=n, lang=S.lang, title=title or None),
                figures_zip(S.results, S.code, lang=S.lang),
            )
    if key in S.cache:
        doc, figs = S.cache[key]
        d1, d2 = st.columns(2)
        d1.download_button(T("Borrador (Word)", "Draft (Word)"), doc, f"{name}_paper.docx", type="primary")
        d2.download_button(T("Figuras (PNG y SVG)", "Figures (PNG and SVG)"), figs, f"{name}_figures.zip")


def page_export() -> None:
    works = S.works
    st.header(T("Exportar", "Export"))
    name = (S.label or "metascience").replace(" ", "_")[:40]

    st.subheader(T("Datos y resultados", "Data and results"))
    st.write(T(
        f"Las obras y los {len(S.results)} resultados que has calculado.",
        f"The works and the {len(S.results)} results you computed.",
    ))  # fmt: skip
    c1, c2, c3, c4 = st.columns(4)
    c1.download_button("Excel", to_excel({"works": works, **S.results}), f"{name}.xlsx")
    c2.download_button("CSV", flat(works).to_csv(index=False).encode("utf-8"), f"{name}.csv")
    c3.download_button("RIS", to_ris(works).encode("utf-8"), f"{name}.ris", help="Zotero, EndNote, Mendeley")
    c4.download_button("BibTeX", to_bibtex(works).encode("utf-8"), f"{name}.bib")
    c5, c6 = st.columns(2)
    c5.download_button("bibliometrix (R)", ms.to_bibliometrix(works).to_csv(index=False).encode("utf-8"),
                       f"{name}_M.csv", help=T('En R: M <- read.csv("…_M.csv"); biblioAnalysis(M)',
                                               'In R: M <- read.csv("…_M.csv"); biblioAnalysis(M)'))  # fmt: skip
    if has("doi"):
        c6.download_button(
            T("Lista de DOI", "List of DOIs"),
            ("\n".join(works["doi"].dropna().str.replace("https://doi.org/", "", regex=False)) + "\n").encode("utf-8"),
            f"{name}_dois.txt",
            help=T("Para scicomm studio u otras herramientas", "For scicomm studio or other tools"),
        )

    networks = [k for k, v in S.results.items()
                if isinstance(v, pd.DataFrame) and {"source", "target", "weight"} <= set(v.columns)]  # fmt: skip
    st.subheader(T("Redes", "Networks"))
    if networks:
        n1, n2, n3 = st.columns(3)
        net = n1.selectbox(T("Red", "Network"), networks) or networks[0]
        fmt = n2.selectbox(T("Formato", "Format"), ["vosviewer", "gephi", "pajek"]) or "vosviewer"
        n3.download_button(T("Descargar", "Download"), network_zip(S.results[net], fmt), f"{net}_{fmt}.zip")
        record(f'ms.export_network({net}, "{net}", format="{fmt}")')
    else:
        st.caption(T("Calcula una red en el paso 3 para exportarla.", "Compute a network in step 3 to export it."))

    st.subheader(T("Informe", "Report"))
    if has("oa_status", "fwci", "is_retracted"):
        st.download_button(T("Informe HTML", "HTML report"), ms.report_html(works, title=S.label or "metascience"),
                           f"{name}_report.html")  # fmt: skip
    else:
        st.caption(T("El informe necesita datos de OpenAlex.", "The report needs OpenAlex data."))

    gathering_section()
    paper_section(name, len(works))

    st.subheader(T("Texto de métodos", "Methods text"))
    st.write(T(
        "Un borrador de la sección de métodos de tu artículo, escrito a partir de lo que has hecho, "
        "con sus referencias. Revísalo y añade lo que solo tú sabes.",
        "A draft of your paper's methods section, written from what you did, with its references. "
        "Check it and add what only you know.",
    ))  # fmt: skip
    methods = methods_text(S.code, n=len(works), lang=S.lang) + reference_note()
    with st.container(border=True, height=420):
        st.markdown(methods.replace("## ", "##### "))
    st.download_button(T("Métodos (Markdown)", "Methods (Markdown)"), methods.encode("utf-8"), f"{name}_methods.md")

    st.subheader(T("Reproducir el análisis", "Repeat the analysis"))
    st.write(T(
        "El código Python de todo lo que has hecho. Ejecútalo para obtener los mismos resultados, "
        "o guarda el proyecto para seguir otro día.",
        "The Python code of everything you did. Run it to get the same results, or save the project "
        "to continue another day.",
    ))  # fmt: skip
    st.code(script(S.code), language="python")
    p1, p2 = st.columns(2)
    p1.download_button(T("Código Python", "Python code"), script(S.code).encode("utf-8"), f"{name}.py")
    p2.download_button(T("Proyecto", "Project"), save_project(works, S.code, settings={"label": S.label}),
                       f"{name}.metascience.zip")  # fmt: skip


# -- main ------------------------------------------------------------------------------------------

if step == 0 or S.works is None:
    if step != 0:
        st.warning(T("Primero importa datos.", "Import data first."))
    page_import()
elif S.works.empty:
    st.info(T("No hay ninguna obra: cambia la búsqueda o elige otro archivo en el paso 1.",
              "There are no works: change the search or choose another file in step 1."))  # fmt: skip
else:
    [page_import, page_explore, page_analyse, page_export][step]()
