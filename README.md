# metascience

[![PyPI](https://img.shields.io/pypi/v/metascience)](https://pypi.org/project/metascience/)
[![Python](https://img.shields.io/pypi/pyversions/metascience)](https://pypi.org/project/metascience/)
[![tests](https://github.com/pablosancheznunez/metascience-py/actions/workflows/tests.yml/badge.svg)](https://github.com/pablosancheznunez/metascience-py/actions/workflows/tests.yml)
[![docs](https://img.shields.io/badge/docs-online-blue)](https://pablosancheznunez.com/metascience-py/)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25287026.svg)](https://doi.org/10.5281/zenodo.25287026)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)
[![ORCID](https://img.shields.io/badge/ORCID-0000--0001--7845--9506-A6CE39?logo=orcid&logoColor=white)](https://orcid.org/0000-0001-7845-9506)

**Measure how research works, with open data that anyone can check.**

For people who study science or have to answer for it: researchers, libraries,
evaluation offices. metascience measures open access, integrity, impact and
collaboration, and every table says where it comes from.

```python
import metascience as ms

works = ms.example_works()               # 500 articles, nothing to download
ms.oa_rate(works, by="year", ci=True)
```

| year | k | n | oa_rate | ci_low | ci_high |
|---|---|---|---|---|---|
| 2015 | 26 | 66 | 0.39 | 0.29 | 0.51 |
| ... | | | | | |
| 2024 | 24 | 32 | 0.75 | 0.58 | 0.87 |
| 2025 | 18 | 29 | 0.62 | 0.44 | 0.77 |

The intervals are there for a reason: 0.75 and 0.62 look different, but with so
few works they cannot be told apart.

**Without programming**: `uvx --from "metascience[app]" metascience app` opens
the same analyses in the browser, in English or Spanish.

The data come from [OpenAlex](https://openalex.org),
[Crossref](https://www.crossref.org) (including the Retraction Watch database)
and [Unpaywall](https://unpaywall.org), or from your own Web of Science, Scopus,
Dimensions, Lens or PubMed files.

## What it measures

- **Open access**: status breakdown, OA rate with confidence intervals,
  licences, and benchmarks against countries or the whole of OpenAlex.
- **Research integrity**: retractions, ORCID coverage, declared funding.
- **Retracted literature**: which references point to retracted work, and
  whether they were cited *after* the retraction (with Crossref dates).
- **Impact and practices**: field-normalized impact (FWCI, top 10% / 1%),
  collaboration, estimated APCs, declared use of AI, fields, study designs
  and SDGs.
- **Science mapping**: co-word, co-authorship, co-citation and coupling
  networks, thematic maps and their evolution, historiograph, Bradford and
  Lotka, three-field plots, and export to VOSviewer, Pajek and Gephi.
- **Forensic scientometrics**: screening signals for human review, including
  tortured phrases, hyperprolific authors, hijacked journals, citation
  concentration, affiliation inflation, duplicate titles, journal output
  explosions and retraction hotspots.
- **Any starting point**: OpenAlex queries, reproducible random samples,
  exports from Web of Science, Scopus, Dimensions, Lens and PubMed (completed
  with OpenAlex), the `M` table of bibliometrix, or the offline OpenAlex
  snapshot. `to_bibliometrix()` hands the data back to R.
- **metascience studio**: a web interface (English, with Spanish) for people who do not
  program: search OpenAlex with journal, institution and topic suggestions, or import
  database exports and your own spreadsheets (with a PRISMA-style flow diagram); answer
  ready research questions in one click; read what each result means and how to report
  it; and download a **Word draft of the paper** with APA tables and figures, plus Excel,
  RIS, BibTeX, bibliometrix, VOSviewer, Gephi, an HTML report and the equivalent Python
  code. Installers to double-click for
  [Windows](https://github.com/pablosancheznunez/metascience-py/releases/latest/download/install-metascience-windows.bat)
  and [macOS](https://github.com/pablosancheznunez/metascience-py/releases/latest/download/install-metascience-mac.command),
  or one line: `uvx --from "metascience[app]" metascience app`.
- **AI assistants**: `metascience mcp` serves the package to Claude and other
  assistants through the Model Context Protocol, with every step written as code.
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

# Forensic screen: signals for human review, not findings
from metascience import forensics as fx
fx.forensic_screen(ms.fetch_works(ror="0xxxxxxxx", years=2024, include_abstracts=True))

# Your own Web of Science / Scopus exports, completed with OpenAlex
works = ms.enrich(ms.read_exports(["savedrecs.txt", "scopus.csv"]))

# Everything in one HTML report
ms.report(works, "report.html")

# Keep the provenance
ms.save(works, "works.csv")          # + works.provenance.json
```

Or from the command line:

```bash
metascience benchmark --ror 0xxxxxxxx --country ES --world --years 2024 --type article
metascience integrity --ror 0xxxxxxxx --years 2020-2024 --by year
metascience report --ror 0xxxxxxxx --years 2020-2024 -o report.html
metascience app        # web interface: pip install "metascience[app]"
```

The [documentation](https://pablosancheznunez.com/metascience-py/) has a
tutorial, the methods and their caveats, and the full API reference.

## API keys

- **OpenAlex**: without a key, requests share a small daily budget per IP
  address and a query returns at most 10,000 works. When the budget is spent,
  metascience says so and keeps what it already received. Get a free key at
  <https://openalex.org/settings/api> and set `OPENALEX_API_KEY`.
- **Crossref**: optional e-mail for the polite pool, in `CROSSREF_MAILTO`.
- **Unpaywall**: e-mail required, in `UNPAYWALL_EMAIL` or `email=`.

Keys and e-mail addresses are sent to the API but never written to the cache.

## Caveats

- Indicators are only as good as the source metadata, so run `quality_report` first.
- A retraction flag is a signal, not a verdict about the authors. The same
  goes for every forensic signal.
- `max_works` returns the most cited works first. For a representative
  sample, use `sample=` and `seed=`.

See [Methods and caveats](https://pablosancheznunez.com/metascience-py/methods/).

## Citing

Author: Pablo Sánchez-Núñez ([ORCID 0000-0001-7845-9506](https://orcid.org/0000-0001-7845-9506)).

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
