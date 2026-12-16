"""metascience: indicators for research on research, built on open scholarly data."""

from .integrity import integrity_summary, retracted
from .openaccess import OA_STATUSES, license_breakdown, oa_breakdown, oa_rate
from .openalex import OpenAlexClient, OpenAlexError, fetch_works, works_to_frame

__version__ = "0.1.0"

__all__ = [
    "OA_STATUSES",
    "OpenAlexClient",
    "OpenAlexError",
    "fetch_works",
    "integrity_summary",
    "license_breakdown",
    "oa_breakdown",
    "oa_rate",
    "retracted",
    "works_to_frame",
]
