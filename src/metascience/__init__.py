"""metascience: indicators for research on research, built on open scholarly data."""

__version__ = "0.2.1"

from .crossref import CrossrefClient, CrossrefError, retraction_dates, update_notices  # noqa: E402
from .integrity import (  # noqa: E402
    citations_after_retraction,
    cited_retracted,
    integrity_summary,
    retracted,
    retraction_summary,
)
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
from .provenance import provenance, save  # noqa: E402
from .quality import quality_report  # noqa: E402
from .stats import proportion_table, wilson_ci  # noqa: E402
from .unpaywall import UnpaywallClient, UnpaywallError, oa_agreement, unpaywall_status  # noqa: E402

__all__ = [
    "OA_STATUSES",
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
