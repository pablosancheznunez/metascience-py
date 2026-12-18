"""metascience: indicators for research on research, built on open scholarly data."""

__version__ = "0.7.0"

from . import aiscience, forensics, indicators, mapping, novelty, texts, transparency, validation  # noqa: E402,E501
from .aiscience import AI_TERMS, LLM_MARKERS, ai_methods, llm_vocabulary  # noqa: E402
from .catalogs import catalog_info, read_catalog, reset_catalogs, update_catalogs  # noqa: E402
from .cite import cite  # noqa: E402
from .crossref import (  # noqa: E402
    CrossrefClient,
    CrossrefError,
    read_retraction_watch,
    retraction_dates,
    update_notices,
)
from .examples import example_works  # noqa: E402
from .forensics import (  # noqa: E402
    figure_reuse,
    forensic_screen,
    integrity_network,
    journal_reciprocity,
    productivity_spikes,
    self_citation,
    text_reuse,
)
from .importers import (  # noqa: E402
    enrich,
    read_bibliometrix,
    read_export,
    read_exports,
    read_pubmed,
    to_bibliometrix,
)
from .indicators import h_index, normalised_citations, production, unit_impact  # noqa: E402
from .integrity import (  # noqa: E402
    citations_after_retraction,
    cited_retracted,
    integrity_summary,
    match_retractions,
    retracted,
    retraction_summary,
)
from .mapping import (
    bradford,
    clusters,
    cocitation,
    collaboration,
    cooccurrence,
    coupling,
    export_network,
    frequencies,
    historiograph,
    local_citations,
    lotka,
    thematic_evolution,
    thematic_map,
    three_fields,
)  # noqa: E402
from .novelty import citation_links, combination_novelty, disruption  # noqa: E402
from .openaccess import (  # noqa: E402
    OA_STATUSES,
    benchmark_oa,
    license_breakdown,
    oa_breakdown,
    oa_counts,
    oa_rate,
)
from .openalex import (  # noqa: E402
    OpenAlexClient,
    OpenAlexError,
    count_works,
    fetch_citing_works,
    fetch_works,
    make_filters,
    works_to_frame,
)
from .practices import (  # noqa: E402
    ai_disclosure_rate,
    apc_summary,
    collaboration_summary,
    impact_summary,
    list_breakdown,
    topic_breakdown,
)
from .provenance import provenance, save  # noqa: E402
from .quality import quality_report  # noqa: E402
from .report import build_report as report_html  # noqa: E402
from .report import report  # noqa: E402
from .snapshot import works_from_snapshot  # noqa: E402
from .stats import proportion_table, wilson_ci  # noqa: E402
from .texts import near_duplicates, readability  # noqa: E402
from .transparency import availability, registrations  # noqa: E402
from .unpaywall import UnpaywallClient, UnpaywallError, oa_agreement, unpaywall_status  # noqa: E402
from .validation import evaluate_detector, matched_controls, retraction_benchmark  # noqa: E402

__all__ = [
    "bradford",
    "citation_links",
    "combination_novelty",
    "disruption",
    "clusters",
    "cocitation",
    "collaboration",
    "cooccurrence",
    "coupling",
    "export_network",
    "frequencies",
    "historiograph",
    "local_citations",
    "lotka",
    "thematic_evolution",
    "thematic_map",
    "three_fields",
    "catalog_info",
    "read_catalog",
    "reset_catalogs",
    "update_catalogs",
    "OA_STATUSES",
    "ai_disclosure_rate",
    "apc_summary",
    "cite",
    "collaboration_summary",
    "enrich",
    "example_works",
    "forensic_screen",
    "forensics",
    "mapping",
    "novelty",
    "impact_summary",
    "list_breakdown",
    "read_bibliometrix",
    "read_export",
    "read_exports",
    "read_pubmed",
    "to_bibliometrix",
    "report",
    "report_html",
    "topic_breakdown",
    "works_from_snapshot",
    "CrossrefClient",
    "CrossrefError",
    "OpenAlexClient",
    "OpenAlexError",
    "UnpaywallClient",
    "UnpaywallError",
    "benchmark_oa",
    "citations_after_retraction",
    "cited_retracted",
    "count_works",
    "fetch_works",
    "integrity_summary",
    "license_breakdown",
    "make_filters",
    "oa_agreement",
    "oa_breakdown",
    "oa_counts",
    "oa_rate",
    "proportion_table",
    "provenance",
    "quality_report",
    "retracted",
    "retraction_dates",
    "retraction_summary",
    "save",
    "unpaywall_status",
    "update_notices",
    "wilson_ci",
    "works_to_frame",
    "aiscience",
    "indicators",
    "texts",
    "transparency",
    "validation",
    "AI_TERMS",
    "LLM_MARKERS",
    "ai_methods",
    "llm_vocabulary",
    "read_retraction_watch",
    "figure_reuse",
    "integrity_network",
    "journal_reciprocity",
    "productivity_spikes",
    "self_citation",
    "text_reuse",
    "h_index",
    "normalised_citations",
    "production",
    "unit_impact",
    "match_retractions",
    "fetch_citing_works",
    "near_duplicates",
    "readability",
    "availability",
    "registrations",
    "evaluate_detector",
    "matched_controls",
    "retraction_benchmark",
]
