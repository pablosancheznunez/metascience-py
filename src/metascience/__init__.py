"""metascience: indicators for research on research, built on open scholarly data."""

__version__ = "0.5.0"

from . import forensics, mapping, novelty  # noqa: E402
from .catalogs import catalog_info, read_catalog, reset_catalogs, update_catalogs  # noqa: E402
from .cite import cite  # noqa: E402
from .crossref import CrossrefClient, CrossrefError, retraction_dates, update_notices  # noqa: E402
from .forensics import forensic_screen  # noqa: E402
from .importers import enrich, read_export, read_exports  # noqa: E402
from .integrity import (  # noqa: E402
    citations_after_retraction,
    cited_retracted,
    integrity_summary,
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
from .unpaywall import UnpaywallClient, UnpaywallError, oa_agreement, unpaywall_status  # noqa: E402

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
    "forensic_screen",
    "forensics",
    "mapping",
    "novelty",
    "impact_summary",
    "list_breakdown",
    "read_export",
    "read_exports",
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
]
