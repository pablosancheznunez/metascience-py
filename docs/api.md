# API reference

## Getting data

::: metascience.openalex
    options:
      members: [fetch_works, count_works, make_filters, works_to_frame, OpenAlexClient]

## Open access

::: metascience.openaccess
    options:
      members: [oa_breakdown, oa_rate, license_breakdown, oa_counts, benchmark_oa, OA_STATUSES]

## Research integrity and retractions

::: metascience.integrity
    options:
      members: [integrity_summary, retracted, cited_retracted, citations_after_retraction, retraction_summary]

::: metascience.crossref
    options:
      members: [update_notices, retraction_dates, CrossrefClient]

## Unpaywall

::: metascience.unpaywall
    options:
      members: [unpaywall_status, oa_agreement, UnpaywallClient]

## Data quality

::: metascience.quality
    options:
      members: [quality_report]

## Provenance

::: metascience.provenance
    options:
      members: [provenance, save]

## Statistics

::: metascience.stats
    options:
      members: [wilson_ci, proportion_table]
