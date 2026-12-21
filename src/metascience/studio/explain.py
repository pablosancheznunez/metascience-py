"""What each result means, how to report it in a paper, and what to say about its limits.

For people who do not program and must write a paper: next to each table the
studio explains what it measures, gives a sentence to adapt for the results
section, and lists the limitations a reviewer will ask about. The same texts
go into the Word draft (:mod:`metascience.studio.draft`).
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from typing import NamedTuple

import pandas as pd

from ..paper import Measure

__all__ = ["EXPLAIN", "MEASURE", "Explanation", "function_of", "functions_by_name"]


class Explanation(NamedTuple):
    """Title, meaning, how to report and limits of one analysis, in Spanish and English."""

    title_es: str
    title_en: str
    what_es: str
    what_en: str
    report_es: str
    report_en: str
    limits_es: str
    limits_en: str

    def get(self, part: str, lang: str) -> str:
        """Return one part (``title``, ``what``, ``report``, ``limits``) in the language."""
        return getattr(self, f"{part}_{'es' if lang == 'es' else 'en'}")


_OA = ("La clasificación de acceso abierto es la de OpenAlex en la fecha de descarga, y cambia con el tiempo; "
       "las obras sin DOI suelen quedar como cerradas aunque no lo sean.",
       "The open access status is OpenAlex's on the download date, and it changes over time; works without a "
       "DOI tend to appear closed even when they are not.")  # fmt: skip
_CIT = ("Las citas dependen del tiempo transcurrido: las obras recientes han tenido menos tiempo para ser citadas, "
        "y la cobertura de OpenAlex varía según campo e idioma.",
        "Citations depend on time: recent works have had less time to be cited, and OpenAlex coverage varies by "
        "field and language.")  # fmt: skip
_NET = ("El mapa depende de los umbrales elegidos (número de nodos, normalización); otros umbrales dan otros "
        "grupos. Las etiquetas de los grupos las pones tú al interpretarlos.",
        "The map depends on the thresholds chosen (number of nodes, normalisation); other thresholds give other "
        "groups. You name the groups when you interpret them.")  # fmt: skip

EXPLAIN: dict[str, Explanation] = {
    "three_fields": Explanation(
        "Gráfico de tres campos", "Three-field plot",
        "Tres columnas (por ejemplo autores, palabras clave y revistas) con los elementos más frecuentes de cada "
        "una; cada banda une dos elementos que aparecen en las mismas obras, y su grosor es el número de obras.",
        "Three columns (for example authors, keywords and journals) with the most frequent items of each; each "
        "band joins two items found in the same works, and its width is the number of works.",
        "«El gráfico de tres campos (Figura k) muestra que A y B publican sobre X sobre todo en la revista R».",
        "\"The three-field plot (Figure k) shows that A and B write about X mostly in journal J.\"",
        "Solo entran los elementos más frecuentes de cada columna, y una obra con varios autores o palabras "
        "cuenta en varias bandas.",
        "Only the most frequent items of each column enter, and a work with several authors or keywords counts "
        "in several bands.",
    ),
    "import_report": Explanation(
        "Aportación de cada base de datos", "What each database contributed",
        "Cuántos registros trae cada archivo, cuántos tienen DOI, cuántos comparte con los demás y cuántos solo "
        "están en él.",
        "How many records each file brings, how many have a DOI, how many it shares with the others and how "
        "many only it holds.",
        "«Web of Science aportó n registros y Scopus m; k estaban en ambas y se contaron una vez».",
        "\"Web of Science contributed n records and Scopus m; k were in both and were counted once.\"",
        "Los duplicados se detectan por DOI y, sin DOI, por título exacto: variantes del título se cuelan.",
        "Duplicates are detected by DOI and, without one, by exact title: variant titles slip through.",
    ),
    "import_flow": Explanation(
        "Diagrama de flujo", "Flow diagram",
        "Los pasos desde los registros identificados hasta los analizados, al modo de PRISMA.",
        "The steps from the records identified to those analysed, in the manner of PRISMA.",
        "«Se identificaron n registros; tras quitar d duplicados quedaron u, de los que f se encontraron en OpenAlex "
        "(Figura 1)».",
        "\"n records were identified; after removing d duplicates, u remained, of which f were found in OpenAlex "
        "(Figure 1).\"",
        "Un análisis bibliométrico no es una revisión sistemática: no hay cribado por título y resumen, y el "
        "diagrama no sustituye a uno de PRISMA completo.",
        "A bibliometric analysis is not a systematic review: there is no screening by title and abstract, and the "
        "diagram does not replace a full PRISMA one.",
    ),
    "frequencies": Explanation(
        "Frecuencias", "Frequencies",
        "Cuántas obras tiene cada fuente, autor, país o palabra clave: quién y qué domina el conjunto.",
        "How many works each source, author, country or keyword has: who and what dominates the set.",
        "«Las fuentes más productivas fueron A (n = …), B (n = …) y C (n = …)».",
        "\"The most productive sources were A (n = …), B (n = …) and C (n = …).\"",
        "Los nombres de autores pueden estar escritos de varias formas, y las obras con muchos autores pesan igual "
        "que las de uno (recuento completo).",
        "Author names may be spelt in several ways, and works with many authors count as much as single-author "
        "works (full counting).",
    ),
    "bradford": Explanation(
        "Núcleo de fuentes (ley de Bradford)", "Core sources (Bradford's law)",
        "Divide las revistas en tres zonas con el mismo número de obras: el núcleo son las pocas revistas que "
        "publican un tercio de todo.",
        "Splits journals into three zones with the same number of works: the core is the few journals that "
        "publish a third of everything.",
        "«El núcleo de Bradford lo forman k revistas, que publican el 33 % de las obras».",
        "\"The Bradford core comprises k journals, which publish 33% of the works.\"",
        "Depende de cómo se buscaron los datos: una búsqueda limitada a ciertas revistas fabrica su propio núcleo.",
        "It depends on how the data were searched: a search limited to some journals makes its own core.",
    ),
    "lotka": Explanation(
        "Productividad de autores (ley de Lotka)", "Author productivity (Lotka's law)",
        "Cuántos autores publican 1, 2, 3… obras. Lo habitual es que la mayoría publique una sola.",
        "How many authors publish 1, 2, 3… works. Usually most publish only one.",
        "«El x % de los autores firmó una sola obra; la distribución se ajusta a la ley de Lotka con exponente β».",
        "\"x% of authors signed a single work; the distribution fits Lotka's law with exponent β.\"",
        "Los homónimos y los nombres escritos de varias formas alteran el recuento.",
        "Homonyms and names spelt in several ways distort the counts.",
    ),
    "oa_breakdown": Explanation(
        "Tipos de acceso abierto", "Types of open access",
        "Reparte las obras entre oro, diamante, híbrido, bronce, verde y cerrado.",
        "Splits works into gold, diamond, hybrid, bronze, green and closed.",
        "«El x % de las obras estaba en acceso abierto: un y % en oro, …».",
        "\"x% of works were open access: y% gold, …\"",
        _OA[0], _OA[1],
    ),
    "oa_rate": Explanation(
        "Proporción de acceso abierto", "Open access share",
        "La proporción de obras en abierto, con su intervalo de confianza del 95 % (Wilson): el rango en el que "
        "probablemente está el valor real.",
        "The share of open works, with its 95% (Wilson) confidence interval: the range in which the true value "
        "probably lies.",
        "«En 2024, el 62 % de las obras estaba en abierto (IC 95 %: 58–66 %)».",
        "\"In 2024, 62% of works were open access (95% CI: 58–66%).\"",
        _OA[0] + " Los años con pocas obras tienen intervalos anchos.",
        _OA[1] + " Years with few works have wide intervals.",
    ),
    "license_breakdown": Explanation(
        "Licencias", "Licences",
        "Qué licencias tienen las obras (CC BY, CC BY-NC…), que dicen qué se puede reutilizar.",
        "Which licences the works carry (CC BY, CC BY-NC…), which say what may be reused.",
        "«El x % de las obras abiertas tenía licencia CC BY».",
        "\"x% of open works carried a CC BY licence.\"",
        "Muchas obras no declaran licencia en los metadatos aunque la tengan.",
        "Many works declare no licence in their metadata even when they have one.",
    ),
    "apc_summary": Explanation(
        "Cargos por publicación (APC)", "Article processing charges (APC)",
        "Cuánto se pagó, aproximadamente, por publicar en abierto, a partir de los precios de lista.",
        "Roughly how much was paid to publish open access, from list prices.",
        "«El gasto estimado en APC fue de X € (precio de lista)».",
        "\"Estimated APC spending was X € (list price).\"",
        "Son precios de lista: no incluyen descuentos, acuerdos transformativos ni exenciones.",
        "These are list prices: they leave out discounts, transformative agreements and waivers.",
    ),
    "impact_summary": Explanation(
        "Impacto normalizado", "Normalised impact",
        "Compara las citas con las de obras del mismo campo, año y tipo (FWCI): 1 es la media mundial; 1,5, un "
        "50 % más. Incluye la proporción de obras entre el 10 % y el 1 % más citadas.",
        "Compares citations with those of works of the same field, year and type (FWCI): 1 is the world "
        "average; 1.5, 50% more. Includes the share of works in the top 10% and 1% most cited.",
        "«El impacto normalizado medio fue de 1,3 (30 % por encima de la media mundial), y el 14 % de las obras "
        "estaba entre el 10 % más citado».",
        "\"Mean normalised impact was 1.3 (30% above the world average), and 14% of works were in the top 10% "
        "most cited.\"",
        _CIT[0] + " Las medias se disparan con unas pocas obras muy citadas: mira también la mediana.",
        _CIT[1] + " Means are pulled up by a few highly cited works: look at the median too.",
    ),
    "unit_impact": Explanation(
        "Impacto por unidad", "Impact per unit",
        "Para cada autor, institución o país: obras, citas, índice h, citas normalizadas (MNCS) y proporción en "
        "el 10 % más citado.",
        "For each author, institution or country: works, citations, h-index, normalised citations (MNCS) and "
        "share in the top 10% most cited.",
        "«Entre las instituciones con al menos 3 obras, A tuvo el mayor MNCS (2,1)».",
        "\"Among institutions with at least 3 works, A had the highest MNCS (2.1).\"",
        _CIT[0] + " Con pocas obras por unidad, el ranking es inestable; el índice h favorece a quien lleva más años.",
        _CIT[1] + " With few works per unit the ranking is unstable; the h-index favours longer careers.",
    ),
    "collaboration_summary": Explanation(
        "Colaboración", "Collaboration",
        "Autores, instituciones y países por obra, y proporción de obras con colaboración internacional.",
        "Authors, institutions and countries per work, and the share of works with international collaboration.",
        "«La media fue de 5,2 autores por obra, y el 31 % de las obras tuvo colaboración internacional».",
        "\"Works had 5.2 authors on average, and 31% involved international collaboration.\"",
        "Las afiliaciones incompletas en los metadatos rebajan la colaboración medida.",
        "Incomplete affiliations in the metadata lower the collaboration measured.",
    ),
    "collaboration": Explanation(
        "Red de colaboración", "Collaboration network",
        "Quién publica con quién (autores, instituciones o países), con recuento fraccionado.",
        "Who publishes with whom (authors, institutions or countries), with fractional counting.",
        "«La red de colaboración entre países tenía n nodos; los vínculos más fuertes fueron A–B y C–D».",
        "\"The country collaboration network had n nodes; the strongest links were A–B and C–D.\"",
        _NET[0], _NET[1],
    ),
    "cooccurrence": Explanation(
        "Red de co-palabras", "Co-word network",
        "Qué palabras clave aparecen juntas en las mismas obras: los temas del campo.",
        "Which keywords appear together in the same works: the topics of the field.",
        "«La red de co-palabras (60 términos, fuerza de asociación) mostró k grupos temáticos: …».",
        "\"The co-word network (60 terms, association strength) showed k thematic groups: …\"",
        _NET[0] + " Las palabras clave de autor y las asignadas por la base de datos dan mapas distintos.",
        _NET[1] + " Author keywords and database-assigned keywords give different maps.",
    ),
    "clusters": Explanation(
        "Grupos de la red", "Network clusters",
        "Comunidades de la red (método de Louvain): conjuntos de nodos más unidos entre sí que con el resto.",
        "Communities of the network (Louvain method): sets of nodes more linked to each other than to the rest.",
        "«El algoritmo de Louvain identificó k grupos (modularidad Q = …)».",
        "\"The Louvain algorithm identified k clusters (modularity Q = …).\"",
        "Louvain tiene un componente aleatorio: con otra semilla, los grupos pequeños pueden cambiar.",
        "Louvain has a random component: with another seed, small clusters may change.",
    ),
    "cocitation": Explanation(
        "Base intelectual (cocitación)", "Intellectual base (co-citation)",
        "Qué obras se citan juntas: las lecturas en las que se apoya el campo y sus escuelas.",
        "Which works are cited together: the readings the field rests on, and its schools.",
        "«El análisis de cocitación de las 60 referencias más citadas mostró k escuelas: …».",
        "\"Co-citation analysis of the 60 most cited references showed k schools: …\"",
        _NET[0] + " Solo ve las referencias que OpenAlex tiene enlazadas.",
        _NET[1] + " It only sees the references OpenAlex has linked.",
    ),
    "coupling": Explanation(
        "Frente de investigación (acoplamiento)", "Research front (coupling)",
        "Qué obras del conjunto citan las mismas referencias: líneas de trabajo actuales.",
        "Which works in the set cite the same references: current lines of work.",
        "«El acoplamiento bibliográfico agrupó las obras en k frentes: …».",
        "\"Bibliographic coupling grouped the works into k fronts: …\"",
        _NET[0], _NET[1],
    ),
    "historiograph": Explanation(
        "Historiógrafo", "Historiograph",
        "Las obras más citadas dentro del conjunto, en el tiempo, con quién cita a quién: la genealogía del campo.",
        "The works most cited within the set, over time, with who cites whom: the field's genealogy.",
        "«El historiógrafo sitúa en A (2005) el origen de la línea que siguen B (2012) y C (2018)».",
        "\"The historiograph places the origin of the line followed by B (2012) and C (2018) in A (2005).\"",
        "Solo cuenta citas entre obras del conjunto: depende de lo completa que sea la búsqueda.",
        "It only counts citations among works in the set: it depends on how complete the search is.",
    ),
    "local_citations": Explanation(
        "Citas locales", "Local citations",
        "Cuántas veces cita cada obra el propio conjunto (no el mundo entero): su importancia para este campo.",
        "How often the set itself (not the whole world) cites each work: its importance for this field.",
        "«La obra más citada localmente fue A (n citas dentro del conjunto)».",
        "\"The most locally cited work was A (n citations within the set).\"",
        "Depende de lo completa que sea la búsqueda y de las referencias enlazadas.",
        "It depends on how complete the search is and on the references linked.",
    ),
    "thematic_map": Explanation(
        "Mapa temático", "Thematic map",
        "Sitúa cada tema según su centralidad (relación con otros temas) y densidad (desarrollo interno): motores, "
        "nicho, básicos y emergentes o en declive.",
        "Places each theme by centrality (ties to other themes) and density (internal development): motor, "
        "niche, basic, and emerging or declining.",
        "«Los temas motores fueron A y B; C aparece como tema emergente o en declive».",
        "\"Motor themes were A and B; C appears as emerging or declining.\"",
        _NET[0] + " Los cuadrantes se definen respecto a la mediana: un tema siempre cae en alguno.",
        _NET[1] + " Quadrants are drawn at the median: every theme falls in one of them.",
    ),
    "thematic_evolution": Explanation(
        "Evolución temática", "Thematic evolution",
        "Cómo pasan los temas de un periodo a otro según las palabras que comparten.",
        "How themes pass from one period to the next through the words they share.",
        "«El tema A del periodo 2010–2015 se dividió en B y C en 2016–2020».",
        "\"Theme A of 2010–2015 split into B and C in 2016–2020.\"",
        _NET[0] + " Los cortes de periodo los eliges tú y cambian el resultado.",
        _NET[1] + " You choose the period cuts, and they change the result.",
    ),
    "integrity_summary": Explanation(
        "Integridad y transparencia", "Integrity and transparency",
        "Por año: obras retractadas, autores con ORCID y obras que declaran financiación.",
        "Per year: retracted works, authors with ORCID and works that declare funding.",
        "«El x % de las obras se había retractado; el y % declaraba financiación».",
        "\"x% of works had been retracted; y% declared funding.\"",
        "Las retractaciones tardan años en llegar: los años recientes parecen más limpios de lo que son.",
        "Retractions take years to arrive: recent years look cleaner than they are.",
    ),
    "forensic_screen": Explanation(
        "Obras con señales", "Works with signals",
        "Señala obras con frases torturadas, autores hiperprolíficos, muchas afiliaciones o citas a retractadas.",
        "Flags works with tortured phrases, hyperprolific authors, many affiliations or citations to retracted works.",
        "«El cribado señaló n obras (x %); tras revisarlas a mano, k mostraban…».",
        "\"The screen flagged n works (x%); after manual review, k showed…\"",
        "Son señales, no pruebas de mala conducta: cada caso debe revisarse a mano antes de afirmar nada, y no se "
        "deben publicar nombres sin esa revisión.",
        "These are signals, not evidence of misconduct: each case must be checked by hand before any claim, and "
        "names must not be published without that check.",
    ),
    "self_citation": Explanation(
        "Autocitas", "Self-citation",
        "Qué parte de las referencias de cada obra cita trabajos de sus propios autores.",
        "What share of each work's references cite work by its own authors.",
        "«La tasa media de autocita fue del x %; n obras superaban el 30 %».",
        "\"The mean self-citation rate was x%; n works exceeded 30%.\"",
        "Algo de autocita es normal; la tasa depende del campo y de la trayectoria de los autores.",
        "Some self-citation is normal; the rate depends on the field and on the authors' careers.",
    ),
    "journal_reciprocity": Explanation(
        "Revistas que se citan entre sí", "Journals citing each other",
        "Parejas de revistas que se citan mucho más de lo que citan al resto (posibles cárteles de citas).",
        "Pairs of journals that cite each other far more than they cite the rest (possible citation cartels).",
        "«n pares de revistas mostraron una reciprocidad anómala: …».",
        "\"n pairs of journals showed anomalous reciprocity: …\"",
        "Revistas hermanas del mismo campo se citan mucho legítimamente; es una señal para investigar, no una "
        "conclusión.",
        "Sister journals in the same field legitimately cite each other a lot; it is a signal to investigate, "
        "not a conclusion.",
    ),
    "productivity_spikes": Explanation(
        "Saltos de producción", "Output spikes",
        "Revistas cuya producción anual se triplica respecto a sus años anteriores.",
        "Journals whose yearly output triples compared with their previous years.",
        "«n revistas triplicaron su producción en un año: …».",
        "\"n journals tripled their output in one year: …\"",
        "Un número especial o un cambio de editorial también producen saltos.",
        "A special issue or a change of publisher also produce spikes.",
    ),
    "quality_report": Explanation(
        "Calidad de los datos", "Data quality",
        "Registros sin DOI, año o fuente, y duplicados, antes de analizar.",
        "Records without DOI, year or source, and duplicates, before the analysis.",
        "«De n registros, x carecían de DOI y se eliminaron y duplicados».",
        "\"Of n records, x lacked a DOI and y duplicates were removed.\"",
        "Los registros incompletos pueden quedar fuera de algunos análisis sin que se note.",
        "Incomplete records may drop out of some analyses unnoticed.",
    ),
}  # fmt: skip



def _open_share(df: pd.DataFrame) -> pd.DataFrame:
    if "closed" in df.columns:  # oa_breakdown gives the share of each status
        return df.assign(open_share=1 - df["closed"])
    return df


# What the paper reports from each table: the column, what names each row, and whether it is a share.
MEASURE: dict[str, Measure] = {
    "frequencies": Measure(value="n", label="item"),
    "bradford": Measure(value="n", label="source"),
    "lotka": Measure(value="n_authors", label="n_works", sentence=False, figure=False),
    "oa_breakdown": Measure(value="open_share", share=True, derive=_open_share, words=("la proporción en abierto", "the open share")),
    "oa_rate": Measure(value="oa_rate", share=True, words=("la proporción en abierto", "the open share")),
    "license_breakdown": Measure(label="license"),
    "apc_summary": Measure(value="estimated_total_usd", words=("el gasto estimado en APC (USD)", "estimated APC spending (USD)")),
    "impact_summary": Measure(value="mean_fwci", share=False, words=("el impacto normalizado medio (FWCI)", "mean normalised impact (FWCI)")),
    "unit_impact": Measure(value="mncs", label="name", share=False, words=("citas normalizadas (MNCS)", "normalised citations (MNCS)")),
    "collaboration_summary": Measure(value="international", share=True, words=("la colaboración internacional", "international collaboration")),
    "thematic_map": Measure(value="frequency", label="label", words=("frecuencia", "frequency")),
    "local_citations": Measure(value="local_citations", label="title", words=("citas locales", "local citations")),
    "historiograph": Measure(kind="network"),
    "integrity_summary": Measure(value="retraction_rate", share=True, words=("la tasa de retractación", "the retraction rate")),
    "forensic_screen": Measure(value="n_signals", label="title", figure=False, words=("número de señales", "number of signals")),
    "self_citation": Measure(value="self_rate", label="openalex_id", share=True, figure=False, words=("tasa de autocita", "self-citation rate")),
    "journal_reciprocity": Measure(value="a_to_b", label="source_a", figure=False, words=("citas de A a B", "citations from A to B")),
    "productivity_spikes": Measure(value="ratio", label="id", figure=False, words=("salto de producción", "output ratio")),
    "import_report": Measure(sentence=False, figure=False),
    "three_fields": Measure(sentence=False, figure=False),
    "import_flow": Measure(sentence=False, figure=False),
    "quality_report": Measure(value="n", label="flag"),
}  # fmt: skip

_CALL = re.compile(r"^\s*(\w+)\s*=\s*ms\.([a-z_]+)\(")


def function_of(code: str) -> str | None:
    """Return the metascience function a line of recorded code calls, or ``None``."""
    m = re.search(r"\bms\.([a-z_]+)\(", code)
    return m.group(1) if m else None


def functions_by_name(code: Iterable[str]) -> dict[str, str]:
    """Return, for each variable the recorded code assigns, the function that made it."""
    out: dict[str, str] = {}
    for line in code:
        m = _CALL.match(line)
        if m:
            out[m.group(1)] = m.group(2)
    return out
