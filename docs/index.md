# metascience

Indicators for **metascience** (research on research) and **forensic
scientometrics**, built only on open scholarly data: [OpenAlex](https://openalex.org),
[Crossref](https://www.crossref.org) (including the Retraction Watch database)
and [Unpaywall](https://unpaywall.org).

Because every source is open, anyone can repeat your analysis. To help with
that, every table records how it was made: source, exact query, retrieval date,
and package version.

## What it measures

| Area | Functions |
|---|---|
| Open access | `oa_breakdown`, `oa_rate`, `license_breakdown`, `oa_counts`, `benchmark_oa` |
| Impact and practices | `impact_summary`, `collaboration_summary`, `apc_summary`, `ai_disclosure_rate`, `topic_breakdown`, `list_breakdown` |
| Forensic scientometrics | `forensic_screen`, `tortured_phrases`, `hyperprolific_authors`, `citation_concentration`, `source_growth`, `retraction_hotspots`, ... |
| Research integrity | `integrity_summary`, `retracted` |
| Retracted literature | `cited_retracted`, `citations_after_retraction`, `retraction_summary`, `update_notices` |
| Data quality | `quality_report`, `oa_agreement` (OpenAlex vs Unpaywall) |
| Reproducibility | `provenance`, `save`, `works_from_snapshot`, `sample=`/`seed=` |
| Other sources | `read_export(s)` + `enrich` for Web of Science, Scopus, Dimensions and Lens |
| Sharing | `report` (HTML), `metascience app` (web interface), `cite` |

Rates come with Wilson confidence intervals. Without them you cannot tell a
real difference from noise, especially for small groups or rare events like
retractions.

## Install

```bash
pip install metascience
```

## In thirty seconds

```python
import metascience as ms

# Open access of an institution vs. its country and the world. Only 3 API requests.
ms.benchmark_oa(
    {
        "My university": {"ror": "0xxxxxxxx"},
        "Spain": {"filters": {"authorships.institutions.country_code": "ES"}},
        "World": {},
    },
    years=2024,
    types="article",
)
```

The same from the command line:

```bash
metascience benchmark --ror 0xxxxxxxx --country ES --world --years 2024 --type article
```

Continue with the [tutorial](tutorial.md).

## Citing

Sánchez-Núñez, P. (2026). *metascience: metascience indicators from open scholarly data*
[Computer software]. Zenodo. <https://doi.org/10.5281/zenodo.25287026>
