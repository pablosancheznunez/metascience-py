# metascience

[![PyPI](https://img.shields.io/pypi/v/metascience)](https://pypi.org/project/metascience/)
[![Python](https://img.shields.io/pypi/pyversions/metascience)](https://pypi.org/project/metascience/)
[![tests](https://github.com/pablosancheznunez/metascience-py/actions/workflows/tests.yml/badge.svg)](https://github.com/pablosancheznunez/metascience-py/actions/workflows/tests.yml)
[![docs](https://img.shields.io/badge/docs-online-blue)](https://pablosancheznunez.com/metascience-py/)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25287026.svg)](https://doi.org/10.5281/zenodo.25287026)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

Indicators for **metascience** (research on research), built only on open
scholarly data: [OpenAlex](https://openalex.org),
[Crossref](https://www.crossref.org) (including the Retraction Watch database)
and [Unpaywall](https://unpaywall.org).

- **Open access**: status breakdown, OA rate with confidence intervals,
  licences, and benchmarks against countries or the whole of OpenAlex.
- **Research integrity**: retractions, ORCID coverage, declared funding.
- **Retracted literature**: which references point to retracted work, and
  whether they were cited *after* the retraction (with Crossref dates).
- **Data quality**: checks to run before trusting any indicator, and an
  OpenAlex vs Unpaywall agreement table.
- **Reproducibility**: every table records its source, exact query, retrieval
  time and package version. `save()` writes the record next to the CSV.

> Status: alpha. The API may still change.

## Install

```bash
pip install metascience
```

## Quick start

```python
import metascience as ms

# Cheap: counts straight from OpenAlex, one request per group
ms.benchmark_oa(
    {
        "My university": {"ror": "0xxxxxxxx"},
        "Spain": {"filters": {"authorships.institutions.country_code": "ES"}},
        "World": {},
    },
    years=2024,
    types="article",
)

# Detailed: download the works
works = ms.fetch_works(ror="0xxxxxxxx", years=(2020, 2024), types="article")
ms.quality_report(works)
ms.oa_rate(works, by="year", ci=True)
ms.integrity_summary(works, by="year")

# Citations to retracted work
works = ms.fetch_works(ror="0xxxxxxxx", years=2024, include_references=True)
cited = ms.citations_after_retraction(ms.cited_retracted(works))

# Keep the provenance
ms.save(works, "works.csv")          # + works.provenance.json
```

Or from the command line:

```bash
metascience benchmark --ror 0xxxxxxxx --country ES --world --years 2024 --type article
metascience integrity --ror 0xxxxxxxx --years 2020-2024 --by year
```

The [documentation](https://pablosancheznunez.com/metascience-py/) has a
tutorial, the methods and their caveats, and the full API reference.

## API keys

- **OpenAlex**: without a key, requests share a small daily budget per IP
  address. Get a free key at <https://openalex.org/settings/api> and set
  `OPENALEX_API_KEY`.
- **Crossref**: optional e-mail for the polite pool, in `CROSSREF_MAILTO`.
- **Unpaywall**: e-mail required, in `UNPAYWALL_EMAIL` or `email=`.

Keys and e-mail addresses are sent to the API but never written to the cache.

## Caveats

- Indicators are only as good as the source metadata, so run `quality_report` first.
- A retraction flag is a signal, not a verdict about the authors.

See [Methods and caveats](https://pablosancheznunez.com/metascience-py/methods/).

## Citing

If you use `metascience` in research, please cite it:

> Sánchez-Núñez, P. (2026). *metascience: metascience indicators from open
> scholarly data* [Computer software]. Zenodo.
> https://doi.org/10.5281/zenodo.25287026

That DOI always points to the latest version. Each release also has its own
DOI on [Zenodo](https://doi.org/10.5281/zenodo.25287026). See also
[CITATION.cff](CITATION.cff) or GitHub's "Cite this repository" button.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

MIT
