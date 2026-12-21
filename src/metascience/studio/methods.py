"""A methods section drafted from what was done in the studio.

Each line of the recorded code names the functions that ran. This module
turns them into sentences, in Spanish or English, with the references each
method needs, the version of the package and the date. The text is a draft:
read it, correct it and add what only the authors know.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from datetime import datetime, timezone

from .. import __version__

__all__ = ["METHODS", "REFERENCES", "methods_text"]

#: Sentence for each function, in Spanish and English, and the references it cites.
METHODS: dict[str, tuple[str, str, tuple[str, ...]]] = {
    "example_works": (
        "Se usó el conjunto de ejemplo del paquete: 500 artículos sobre fábricas de artículos y frases "
        "torturadas, de OpenAlex.",
        "The package's example set was used: 500 articles on paper mills and tortured phrases, from OpenAlex.",
        ("openalex",),
    ),
    "fetch_works": (
        "Los registros se descargaron de OpenAlex con la consulta que figura en el código.",
        "Records were downloaded from OpenAlex with the query given in the code.",
        ("openalex",),
    ),
    "read_exports": (
        "Los registros se importaron de exportaciones de bases de datos bibliográficas y se eliminaron los "
        "duplicados por DOI y, en su defecto, por título.",
        "Records were imported from bibliographic database exports, and duplicates were removed by DOI and, "
        "failing that, by title.",
        (),
    ),
    "read_spreadsheet": (
        "Los registros se importaron de una hoja de cálculo propia, indicando qué columna contenía cada dato.",
        "Records were imported from the authors' own spreadsheet, stating which column held each field.",
        (),
    ),
    "import_flow": (
        "El proceso de selección se resume en un diagrama de flujo al modo de PRISMA 2020 (Page et al., 2021): "
        "registros identificados en cada base de datos, duplicados eliminados y registros analizados.",
        "The selection process is summarised in a flow diagram in the manner of PRISMA 2020 (Page et al., 2021): "
        "records identified in each database, duplicates removed and records analysed.",
        ("prisma",),
    ),
    "read_pubmed": (
        "Los registros se importaron de una exportación de PubMed en formato MEDLINE.",
        "Records were imported from a PubMed export in MEDLINE format.",
        (),
    ),
    "read_bibliometrix": (
        "Los registros se importaron de una tabla de bibliometrix.",
        "Records were imported from a bibliometrix table.",
        ("bibliometrix",),
    ),
    "enrich": (
        "Cada registro se completó con OpenAlex a partir de su DOI.",
        "Each record was completed from OpenAlex by its DOI.",
        ("openalex",),
    ),
    "quality_report": (
        "Antes del análisis se comprobó la calidad de los metadatos (registros sin DOI, sin año, sin fuente "
        "o duplicados).",
        "Metadata quality was checked before analysis (records without DOI, year or source, and duplicates).",
        (),
    ),
    "frequencies": (
        "Se contaron las fuentes, autores, palabras clave y países más frecuentes.",
        "The most frequent sources, authors, keywords and countries were counted.",
        (),
    ),
    "bradford": (
        "El núcleo de fuentes se identificó con la ley de Bradford.",
        "Core sources were identified with Bradford's law.",
        ("bradford",),
    ),
    "lotka": (
        "La productividad de los autores se describió con la ley de Lotka.",
        "Author productivity was described with Lotka's law.",
        ("lotka",),
    ),
    "oa_breakdown": (
        "El acceso abierto se clasificó según el estado que asigna OpenAlex (oro, diamante, híbrido, bronce, "
        "verde o cerrado).",
        "Open access was classified by the status OpenAlex assigns (gold, diamond, hybrid, bronze, green or "
        "closed).",
        ("openalex",),
    ),
    "oa_rate": (
        "La proporción de acceso abierto se estimó con intervalos de confianza de Wilson al 95 %.",
        "The open access share was estimated with 95% Wilson confidence intervals.",
        ("wilson",),
    ),
    "license_breakdown": ("Se contaron las licencias de las obras.", "Licences were counted.", ()),
    "apc_summary": (
        "Los cargos por publicación se estimaron con los precios de lista que recoge OpenAlex.",
        "Article processing charges were estimated from the list prices OpenAlex records.",
        ("openalex",),
    ),
    "impact_summary": (
        "El impacto se normalizó por campo con el FWCI de OpenAlex y la proporción de obras en el 10 % y el "
        "1 % más citado.",
        "Impact was field-normalised with OpenAlex's FWCI and the share of works in the top 10% and 1% most "
        "cited.",
        ("openalex", "waltman"),
    ),
    "normalised_citations": (
        "Las citas de cada obra se dividieron por la media de las obras del mismo campo, año y tipo.",
        "Each work's citations were divided by the mean of works of the same field, year and type.",
        ("waltman",),
    ),
    "unit_impact": (
        "Para cada unidad (autor, institución, país o fuente) se calcularon las citas, el índice h, el MNCS "
        "y la proporción de obras en el 10 % más citado.",
        "For each unit (author, institution, country or source), citations, the h-index, the MNCS and the "
        "share of works in the top 10% were computed.",
        ("hirsch", "waltman"),
    ),
    "production": (
        "La producción se contó de forma completa y fraccionaria.",
        "Output was counted in whole and fractional terms.",
        ("waltman",),
    ),
    "local_citations": (
        "Se contaron las citas que cada obra recibe dentro del conjunto (citas locales).",
        "Citations each work receives within the set (local citations) were counted.",
        (),
    ),
    "historiograph": (
        "Las citas entre las obras más citadas localmente se representaron como historiógrafo.",
        "Citations among the most locally cited works were drawn as a historiograph.",
        ("garfield",),
    ),
    "collaboration_summary": (
        "Se describieron los patrones de colaboración (autores, instituciones y países por obra).",
        "Collaboration patterns (authors, institutions and countries per work) were described.",
        (),
    ),
    "collaboration": (
        "Las redes de colaboración se construyeron con recuento fraccionario.",
        "Collaboration networks were built with fractional counting.",
        ("perianes",),
    ),
    "thematic_map": (
        "Los temas se identificaron por agrupamiento de la red de co-palabras y se situaron en un mapa "
        "estratégico de centralidad y densidad.",
        "Themes were identified by clustering the co-word network and placed on a strategic diagram of "
        "centrality and density.",
        ("callon", "cobo", "blondel"),
    ),
    "thematic_evolution": (
        "La evolución temática se siguió entre periodos por las palabras compartidas por los temas.",
        "Thematic evolution was traced across periods by the words themes share.",
        ("cobo",),
    ),
    "cooccurrence": (
        "La red de co-palabras se normalizó con la fuerza de asociación.",
        "The co-word network was normalised with the association strength.",
        ("vaneck",),
    ),
    "cocitation": (
        "La base intelectual se describió con una red de cocitación.",
        "The intellectual base was described with a co-citation network.",
        ("small",),
    ),
    "coupling": (
        "El frente de investigación se describió con una red de acoplamiento bibliográfico.",
        "The research front was described with a bibliographic coupling network.",
        ("kessler",),
    ),
    "clusters": (
        "Las comunidades de cada red se detectaron con el método de Louvain.",
        "Communities in each network were detected with the Louvain method.",
        ("blondel",),
    ),
    "integrity_summary": (
        "Se resumieron las señales de transparencia e integridad: retractaciones, ORCID y financiación.",
        "Transparency and integrity signals were summarised: retractions, ORCID and funding.",
        (),
    ),
    "forensic_screen": (
        "Se aplicó un cribado forense (frases torturadas, autores hiperprolíficos, afiliaciones múltiples, "
        "citas a obras retractadas). Sus señales se revisaron a mano: no son pruebas de mala conducta.",
        "A forensic screen was applied (tortured phrases, hyperprolific authors, multiple affiliations, "
        "citations to retracted works). Its signals were reviewed by hand: they are not findings of "
        "misconduct.",
        ("cabanac",),
    ),
    "self_citation": (
        "Se midió la proporción de referencias de cada obra que citan obras de sus propios autores.",
        "The share of each work's references that cite works by its own authors was measured.",
        (),
    ),
    "journal_reciprocity": (
        "Se buscaron pares de revistas que se citan entre sí mucho más de lo que citan al resto "
        "(posibles cárteles de citas).",
        "Pairs of journals citing each other far more than they cite the rest were sought (possible "
        "citation cartels).",
        (),
    ),
    "productivity_spikes": (
        "Se señalaron las fuentes cuya producción anual triplica la de sus años anteriores.",
        "Sources whose yearly output is three times that of their previous years were flagged.",
        (),
    ),
}

REFERENCES: dict[str, str] = {
    "prisma": "Page, M. J., McKenzie, J. E., Bossuyt, P. M., et al. (2021). The PRISMA 2020 statement: An updated "
    "guideline for reporting systematic reviews. BMJ, 372, n71. https://doi.org/10.1136/bmj.n71",
    "openalex": "Priem, J., Piwowar, H., & Orr, R. (2022). OpenAlex: A fully-open index of scholarly works, "
    "authors, venues, institutions, and concepts. arXiv:2205.01833.",
    "bibliometrix": "Aria, M., & Cuccurullo, C. (2017). bibliometrix: An R-tool for comprehensive science "
    "mapping analysis. Journal of Informetrics, 11(4), 959-975.",
    "bradford": "Bradford, S. C. (1934). Sources of information on specific subjects. Engineering, 137, 85-86.",
    "lotka": "Lotka, A. J. (1926). The frequency distribution of scientific productivity. Journal of the "
    "Washington Academy of Sciences, 16(12), 317-323.",
    "wilson": "Wilson, E. B. (1927). Probable inference, the law of succession, and statistical inference. "
    "Journal of the American Statistical Association, 22(158), 209-212.",
    "waltman": "Waltman, L. (2016). A review of the literature on citation impact indicators. Journal of "
    "Informetrics, 10(2), 365-391.",
    "hirsch": "Hirsch, J. E. (2005). An index to quantify an individual's scientific research output. PNAS, "
    "102(46), 16569-16572.",
    "garfield": "Garfield, E. (2004). Historiographic mapping of knowledge domains literature. Journal of "
    "Information Science, 30(2), 119-145.",
    "perianes": "Perianes-Rodriguez, A., Waltman, L., & van Eck, N. J. (2016). Constructing bibliometric "
    "networks: A comparison between full and fractional counting. Journal of Informetrics, 10(4), 1178-1195.",
    "callon": "Callon, M., Courtial, J. P., & Laville, F. (1991). Co-word analysis as a tool for describing "
    "the network of interactions between basic and technological research. Scientometrics, 22(1), 155-205.",
    "cobo": "Cobo, M. J., López-Herrera, A. G., Herrera-Viedma, E., & Herrera, F. (2011). An approach for "
    "detecting, quantifying, and visualizing the evolution of a research field. Journal of Informetrics, "
    "5(1), 146-166.",
    "vaneck": "van Eck, N. J., & Waltman, L. (2009). How to normalize cooccurrence data? Journal of the "
    "American Society for Information Science and Technology, 60(8), 1635-1651.",
    "small": "Small, H. (1973). Co-citation in the scientific literature. Journal of the American Society for "
    "Information Science, 24(4), 265-269.",
    "kessler": "Kessler, M. M. (1963). Bibliographic coupling between scientific papers. American "
    "Documentation, 14(1), 10-25.",
    "blondel": "Blondel, V. D., Guillaume, J.-L., Lambiotte, R., & Lefebvre, E. (2008). Fast unfolding of "
    "communities in large networks. Journal of Statistical Mechanics, P10008.",
    "cabanac": "Cabanac, G., Labbé, C., & Magazinov, A. (2021). Tortured phrases: A dubious writing style "
    "emerging in science. arXiv:2107.06751.",
}

_CALL = re.compile(r"\bms\.([a-z_]+)\(")


def methods_text(
    code: Iterable[str],
    *,
    n: int | None = None,
    lang: str = "en",
    citation: str | None = None,
    methods: Mapping[str, tuple[str, str, tuple[str, ...]]] = METHODS,
    references: Mapping[str, str] = REFERENCES,
) -> str:
    """Draft the methods section (Markdown) of what the recorded ``code`` did, with its references.

    ``n`` is the number of records analysed; ``citation`` the package's
    citation (by default, :func:`metascience.cite`).
    """
    from ..cite import cite

    es = lang == "es"
    seen: list[str] = []
    for line in code:
        for name in _CALL.findall(line):
            if name in methods and name not in seen:
                seen.append(name)
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    lines = ["## Métodos" if es else "## Methods", ""]
    tool = (
        f"El análisis se hizo con metascience {__version__} (Python) el {today}"
        if es
        else f"The analysis was made with metascience {__version__} (Python) on {today}"
    )
    if n is not None:
        tool += f", sobre {n:,} registros." if es else f", on {n:,} records."
    else:
        tool += "."
    lines.append(tool)
    keys: list[str] = []
    sentences = []
    for name in seen:
        sentence_es, sentence_en, refs = methods[name]
        sentences.append(sentence_es if es else sentence_en)
        keys += [k for k in refs if k not in keys]
    if sentences:
        lines += ["", " ".join(sentences)]
    lines += [
        "",
        "El código que reproduce el análisis se publica como material complementario."
        if es
        else "The code that reproduces the analysis is published as supplementary material.",
        "",
        "## Referencias" if es else "## References",
        "",
    ]
    cited = sorted([references[k] for k in keys if k in references] + [citation or cite()])
    lines += [f"- {r}" for r in cited]
    return "\n".join(lines) + "\n"
