# metascience

Indicators for **metascience** (research on research), built on open
scholarly data.

`metascience` downloads publication records from
[OpenAlex](https://openalex.org) for an institution, a group or any other
filter. It turns them into a tidy `pandas` table and computes indicators of
**open access** and **research integrity**. Because it only uses open data
sources, anyone can reproduce your analysis.

> Status: alpha (0.1.0). The API may still change.

This is the Python side of the
[metascience ecosystem](https://github.com/pablosancheznunez/metascience). That
project is an R package that catalogues research assessment, integrity and
reproducibility tools.

## Install

```bash
pip install metascience            # once released on PyPI
pip install -e ".[dev]"            # from a local clone, for development
```

## Quick start

```python
import metascience as ms

# All articles of an institution (by ROR id) published 2020-2024
works = ms.fetch_works(ror="0xxxxxxxx", years=(2020, 2024), types="article")

ms.oa_breakdown(works, by="year")     # share of diamond/gold/hybrid/green/bronze/closed
ms.oa_rate(works, by="year")          # share open in any form
ms.license_breakdown(works)           # CC-BY, CC-BY-NC, no licence...

ms.integrity_summary(works, by="year")  # retractions, ORCID coverage, funder declared
ms.retracted(works)                     # the retracted works themselves
```

Any [OpenAlex filter](https://docs.openalex.org/api-entities/works/filter-works)
can be passed through `filters=`:

```python
ms.fetch_works(filters={"authorships.author.id": "A5000000000"}, years=(2015, 2024))
```

### The `works` table

| column | meaning |
|---|---|
| `openalex_id`, `doi`, `title`, `year`, `type`, `language`, `source` | bibliographic data |
| `is_oa`, `oa_status` | open access flag and status (`diamond`, `gold`, `hybrid`, `green`, `bronze`, `closed`) |
| `license` | licence of the best open copy |
| `is_retracted` | retraction flag (Crossref / Retraction Watch via OpenAlex) |
| `n_authors`, `n_authors_orcid` | authorships, and how many carry an ORCID |
| `has_funder` | at least one funder declared |
| `cited_by_count` | citations in OpenAlex |

## OpenAlex API key

OpenAlex requests without a key share one small daily budget per IP address. For
real work, get a free personal key at <https://openalex.org/settings/api> and
either pass it or set an environment variable:

```python
client = ms.OpenAlexClient(api_key="...")
works = ms.fetch_works(ror="0xxxxxxxx", years=2024, client=client)
```

```bash
export OPENALEX_API_KEY=...        # PowerShell: $env:OPENALEX_API_KEY = "..."
```

Downloaded pages are cached in `.metascience_cache/`, so running the same query
again costs nothing. The key is never written to the cache. Use
`OpenAlexClient(cache_dir=None)` to turn caching off.

## Caveats

- Indicators are only as good as the source metadata. Affiliation, OA status and
  retraction flags in OpenAlex have known gaps, so check important cases at the source.
- A retraction flag is a signal, not a verdict about the authors.

## Roadmap

- Citations to retracted works.
- Self-citation and journal-level warning signals.
- Data and code availability statements.
- More sources (Crossref, Unpaywall, ORCID).

## Development

```bash
python -m venv .venv && .venv/Scripts/activate   # or source .venv/bin/activate
pip install -e ".[dev]"
pytest -m "not live"     # offline tests
pytest -m live           # one small call to the real OpenAlex API
```

## License

MIT
