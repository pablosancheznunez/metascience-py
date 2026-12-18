# API reference

## Getting data

::: metascience.openalex
    options:
      members: [fetch_works, fetch_citing_works, count_works, make_filters, works_to_frame, abstract_from_index, OpenAlexClient]

::: metascience.importers
    options:
      members: [read_export, read_exports, enrich, detect_database, EXPORT_COLUMNS]

::: metascience.snapshot
    options:
      members: [works_from_snapshot, iter_snapshot]

## Open access

::: metascience.openaccess
    options:
      members: [oa_breakdown, oa_rate, license_breakdown, oa_counts, benchmark_oa, OA_STATUSES]

## Impact, collaboration and research practices

::: metascience.practices
    options:
      members: [impact_summary, collaboration_summary, apc_summary, ai_disclosure_rate, list_breakdown, topic_breakdown]

## Research integrity and retractions

::: metascience.integrity
    options:
      members: [integrity_summary, retracted, match_retractions, cited_retracted, citations_after_retraction, retraction_summary]

::: metascience.crossref
    options:
      members: [update_notices, retraction_dates, read_retraction_watch, CrossrefClient]

## Science mapping

::: metascience.mapping
    options:
      members: [frequencies, bradford, lotka, cooccurrence, collaboration, cocitation, coupling, local_citations, historiograph, clusters, thematic_map, thematic_evolution, three_fields, export_network, to_networkx]

## Bibliometric indicators

::: metascience.indicators
    options:
      members: [production, h_index, normalised_citations, unit_impact]

## Novelty and disruption

::: metascience.novelty
    options:
      members: [disruption, combination_novelty, citation_links]

## Forensic scientometrics

::: metascience.forensics
    options:
      members: [forensic_screen, tortured_phrases, load_phrases, hijacked_sources, affiliation_inflation, duplicate_titles, retraction_hotspots, hyperprolific_authors, citation_concentration, source_growth, productivity_spikes, self_citation, journal_reciprocity, text_reuse, figure_reuse, integrity_network, TORTURED_PHRASES, HYPERPROLIFIC_THRESHOLD]

## Detector validation

::: metascience.validation
    options:
      members: [evaluate_detector, matched_controls, retraction_benchmark]

## Transparency

::: metascience.transparency
    options:
      members: [availability, registrations, DATA_REPOSITORIES, CODE_REPOSITORIES]

## AI in science

::: metascience.aiscience
    options:
      members: [ai_methods, llm_vocabulary, AI_TERMS, LLM_MARKERS]

## Texts

::: metascience.texts
    options:
      members: [near_duplicates, readability]

## Unpaywall

::: metascience.unpaywall
    options:
      members: [unpaywall_status, oa_agreement, UnpaywallClient]

## Data quality

::: metascience.quality
    options:
      members: [quality_report]

## Reports and citation

::: metascience.report
    options:
      members: [report, build_report]

::: metascience.cite
    options:
      members: [cite]

## Reference tables

::: metascience.catalogs
    options:
      members: [update_catalogs, catalog_info, reset_catalogs, read_catalog, data_dir, CATALOGS]

## Provenance

::: metascience.provenance
    options:
      members: [provenance, save]

## Statistics

::: metascience.stats
    options:
      members: [wilson_ci, proportion_table]
