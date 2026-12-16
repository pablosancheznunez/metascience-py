---
title: 'metascience: reproducible open access and research integrity indicators from open scholarly data'
tags:
  - Python
  - metascience
  - meta-research
  - open access
  - research integrity
  - retractions
  - bibliometrics
authors:
  - name: Pablo Sánchez-Núñez
    orcid: 0000-0001-7845-9506
    affiliation: 1
affiliations:
  - name: Universidad Carlos III de Madrid, Spain
    index: 1
date: 16 December 2026
bibliography: paper.bib
---

# Summary

Metascience, or meta-research, studies how research is done, reported,
evaluated and rewarded, with the aim of improving it [@Ioannidis2015;
@Munafo2017]. Many of its questions start from publication records. What share
of an institution's output is openly available? How often does it rely on work
that has since been retracted? Are authors identified with persistent
identifiers? `metascience` is a Python package that answers these questions
using only open scholarly data: OpenAlex [@Priem2022], Crossref
[@Hendricks2020], which now includes the Retraction Watch database, and
Unpaywall [@Piwowar2018]. It turns API responses into tidy `pandas` tables. It
computes open access, integrity and retraction indicators with confidence
intervals, and records the provenance of every table so that the analysis can
be repeated.

# Statement of need

Indicators of open access and research integrity are increasingly used in
research assessment, institutional reporting and metascience studies. In
practice, they are often produced with proprietary databases that others
cannot query, or with ad hoc scripts that are rarely shared. Several
open-source clients exist for individual sources. However, researchers and
research support staff still have to write their own code to combine sources,
define indicators, handle paging, rate limits and caching, and report
uncertainty. As a result, the same indicator can be computed differently from
one study to the next, and often cannot be reproduced.

`metascience` gathers these steps in one tested package with documented
definitions. It is aimed at metascience researchers, bibliometricians, and
the library and research-office staff who produce institutional indicators.

# State of the field

General-purpose clients already give programmatic access to these sources.
Examples are `pyalex` for OpenAlex in Python, `openalexR` in R, and Crossref
clients in several languages. Bibliometric suites such as `bibliometrix`
focus on science mapping from exported records. These tools retrieve or
explore records. They do not define indicators, report their uncertainty or
record provenance. `metascience` builds on the same open sources and adds
that missing layer: documented open access and integrity indicators,
confidence intervals, retraction-aware citation analysis, data-quality checks
and machine-readable provenance.

<!-- TODO (author): check this list and add citations for the tools named. -->

# Software design

The package has three layers. A shared HTTP client (`_http.JSONClient`)
handles retries, `Retry-After`, caching with optional expiry, and private
parameters (API keys and e-mail addresses), which are sent but never cached.
Source-specific clients (`OpenAlexClient`, `CrossrefClient`,
`UnpaywallClient`) build on it and return flat `pandas` tables with stable
column names. Indicator modules (`openaccess`, `integrity`, `quality`) work on
those tables and do not call the APIs, so they can also be used on data
obtained elsewhere. The exceptions are the count-based functions, which query
OpenAlex aggregates directly.

Provenance is stored in `pandas`' `attrs` mechanism instead of a wrapper
class. Users therefore work with ordinary data frames. Every indicator
function copies the record of its input and appends the step it applied.
The tests use recorded API responses, so they run offline. A separate set of
`live` tests checks the assumptions the package makes about the real APIs.

# Functionality

- **Data access.** `fetch_works` downloads OpenAlex records for institutions
  (by ROR identifier), years, work types or any OpenAlex filter. It uses
  cursor paging, retries that respect `Retry-After`, and a disk cache that
  never stores API keys. Paratext is excluded by default. For large groups,
  `oa_counts` and `count_works` use OpenAlex's `group_by` facility, which needs
  one request per group whatever its size.
- **Open access.** `oa_breakdown`, `oa_rate` and `license_breakdown` describe
  the open access status of a set of works. `benchmark_oa` compares an
  institution with countries or with the whole of OpenAlex.
  `unpaywall_status` and `oa_agreement` give a second opinion from Unpaywall.
- **Research integrity.** `integrity_summary` reports retraction rates, ORCID
  coverage of authorships and the share of works with a declared funder.
  `cited_retracted` finds references to retracted works. With retraction dates
  from Crossref (`update_notices`), `citations_after_retraction` identifies
  citations made after the retraction, a phenomenon studied in the
  bibliometric literature [@BarIlan2017].
- **Uncertainty.** Rates are reported with Wilson score intervals
  [@Wilson1927], which behave well for small groups and for rare events such
  as retractions.
- **Data quality and provenance.** `quality_report` flags missing metadata,
  duplicates and incomplete downloads before any indicator is trusted. Each
  table carries a provenance record with the source, exact query, retrieval
  time, total results and package version. Derived tables inherit it, and
  `save` writes it next to the data.

The package also provides a `metascience` command for common tasks. It is
documented with a tutorial and a methods page that explains each indicator
and its limitations. It is tested on Linux, Windows and macOS against recorded
API responses, and a small set of tests runs against the live APIs.

# Research impact statement

`metascience` is designed for institutional reporting on open access and
research integrity, and for metascience studies of the open access status
and retraction exposure of research outputs.

<!-- TODO (author): JOSS requires evidence of research use, at least by the
developers. Before submitting, describe the studies, reports or projects in
which the package has been used, with citations or links. -->

# AI usage disclosure

Generative AI was used in developing this software and its documentation.
Claude Opus 5.5 (Anthropic), through Claude Code, was used to write and
refactor source code, tests, documentation and continuous-integration
configuration, and to draft this manuscript. The author defined the scope and
design of the package, reviewed and validated all AI-assisted code, tests,
documentation and text, checked every reference against Crossref or DataCite,
and takes full responsibility for the content.

<!-- TODO (author): confirm that this statement is accurate and complete
before submitting, and adjust it to match how you reviewed the work. -->

# Acknowledgements

The package depends on the open infrastructure provided by OpenAlex, Crossref,
Retraction Watch and Unpaywall.

# References
