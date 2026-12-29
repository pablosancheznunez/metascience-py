# Tutorial

This walk-through analyses one institution. Replace `0xxxxxxxx` with its
[ROR id](https://ror.org). You can look it up by name at
`https://api.ror.org/organizations?query=<name>`.

## 0. API keys and the cache

OpenAlex requests without a key share a small daily budget per IP address. Get
a free key at <https://openalex.org/settings/api> and set it once:

```bash
export OPENALEX_API_KEY=...        # PowerShell: $env:OPENALEX_API_KEY = "..."
```

Every answer is kept in memory until Python closes, so repeating a query costs
nothing, and nothing is written to your computer. To keep the answers between
sessions, give a folder: `OpenAlexClient(cache_dir="answers")`; with
`max_age=86400`, those older than a day are asked again. To turn the cache off, use `cache_dir=None`.

## 1. Cheap counts first

`oa_counts` and `benchmark_oa` use OpenAlex's `group_by`. They need one request
per group (or per group and year), whatever the number of works:

```python
import metascience as ms

ms.oa_counts(ror="0xxxxxxxx", years=(2020, 2024), by_year=True, share=True)

ms.benchmark_oa(
    {"Us": {"ror": "0xxxxxxxx"},
     "Spain": {"filters": {"authorships.institutions.country_code": "ES"}}},
    years=(2020, 2024), by_year=True, types="article",
)
```

The benchmark returns the share of each status, `n`, `oa_rate` and its 95%
Wilson interval (`ci_low`, `ci_high`). If two intervals overlap a lot, do not
read much into the difference.

## 2. Download the works when you need detail

```python
works = ms.fetch_works(ror="0xxxxxxxx", years=(2020, 2024), types="article")
ms.quality_report(works)     # check this before trusting anything else
```

Paratext (covers, tables of contents, front matter) is left out by default.
Pass `exclude_paratext=False` to keep it.

```python
ms.oa_breakdown(works, by="year")
ms.oa_rate(works, by="year", ci=True)
ms.license_breakdown(works)
ms.integrity_summary(works, by="year")   # retractions (with CI), ORCID, funders
ms.retracted(works)
```

For a representative picture, use a random sample (`sample=2000, seed=1`)
instead of `max_works`, which returns the most cited works first.

## 2b. Impact, collaboration, APCs and more

```python
ms.impact_summary(works, by="year")         # FWCI, top 10% / 1% with CIs
ms.collaboration_summary(works, by="year")  # international, multi-institution
ms.apc_summary(works, by="year")            # estimated APCs (USD)
ms.ai_disclosure_rate(works, by="year")     # declared use of AI
ms.topic_breakdown(works, "field")          # OpenAlex fields
ms.list_breakdown(works, "study_designs")   # RCTs, reviews, ...
ms.list_breakdown(works, "sdgs")            # Sustainable Development Goals
```

## 3. Citations to retracted work

```python
works = ms.fetch_works(ror="0xxxxxxxx", years=2024, include_references=True)
cited = ms.cited_retracted(works)              # about 1 request per 100 references
cited = ms.citations_after_retraction(cited)   # adds Crossref retraction dates
ms.retraction_summary(cited)                   # per citing work
```

`cited_after_retraction` is `True` when the citing work appeared in a later
year than the retraction. It is `<NA>` when both happened in the same year,
because publication dates are only reliable to the year.

!!! note
    Citing a retracted paper is not always a mistake. Papers that discuss the
    retraction itself also cite it. Treat these results as leads to check.

## 4. A second opinion on open access

```python
up = ms.unpaywall_status(works["doi"], email="you@example.org")
table, agreement = ms.oa_agreement(works, up)
```

## 4b. Forensic screening

```python
from metascience import forensics as fx

works = ms.fetch_works(ror="0xxxxxxxx", years=2024, include_abstracts=True)
fx.forensic_screen(works)
```

See [Forensic scientometrics](forensics.md) before using these results.

## 5. Keep the provenance

```python
ms.provenance(works)          # source, query, retrieval time, version...
ms.save(works, "works.csv")   # also writes works.provenance.json
```

Tables derived from `works` inherit its provenance and list the steps applied
in `derived_by`.
