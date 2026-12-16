# Changelog

## 0.2.1 (2026-12-16)

- Citation metadata: ORCID in `CITATION.cff` and a `.zenodo.json` file, so that each release gets a DOI on Zenodo.

## 0.2.0 (2026-12-16)

### New

- `oa_counts()` and `count_works()`: counts straight from OpenAlex `group_by`,
  one request per group, without downloading works.
- `benchmark_oa()`: compare an institution with countries or the whole of
  OpenAlex, with confidence intervals.
- Confidence intervals: `oa_rate(..., ci=True)`, plus `retraction_ci_low` and
  `retraction_ci_high` in `integrity_summary()`. Both use the Wilson interval
  (`wilson_ci()`, `proportion_table()`).
- Citations to retracted work: `fetch_works(include_references=True)`,
  `cited_retracted()`, `citations_after_retraction()`, `retraction_summary()`.
- Crossref: `update_notices()` (retractions, corrections and expressions of
  concern, including Retraction Watch) and `retraction_dates()`.
- Unpaywall: `unpaywall_status()` and `oa_agreement()`.
- `quality_report()`: missing metadata, paratext, duplicates, and works left
  out of a capped download.
- Provenance: every table records its source, query, retrieval time, total
  results and package version in `df.attrs`. Derived tables inherit it.
  `provenance()` reads it and `save()` writes it as JSON next to the CSV.
- `metascience` command with `fetch`, `oa`, `benchmark`, `integrity` and
  `quality` subcommands.
- Documentation site (MkDocs) with a tutorial, methods and API reference.
- `CITATION.cff`.

### Changed

- Paratext is excluded by default (`exclude_paratext=True`). The tables have a
  new `is_paratext` column.
- The cache stores the retrieval time, and `max_age=` makes old answers expire.
  Caches written by 0.1 are still read.
- Retries honour `Retry-After`.
- CI: updated GitHub Actions; tests on Python 3.10 to 3.14.

## 0.1.0 (2026-12-16)

- First version.
- `metascience.openalex`: download works from OpenAlex with paging, retries and a local cache.
- `metascience.openaccess`: open access status breakdown, overall and by group.
- `metascience.integrity`: retracted works and integrity summary.
