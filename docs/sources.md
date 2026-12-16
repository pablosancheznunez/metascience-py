# Data sources: exports and snapshots

## Exports from Web of Science, Scopus, Dimensions and Lens

Many studies start from records exported from a bibliographic database.
`metascience` reads those files and completes them with OpenAlex by DOI, so
every indicator in the package works on them:

```python
import metascience as ms

exported = ms.read_exports(["savedrecs.txt", "scopus.csv"])   # deduplicated by DOI/title
works = ms.enrich(exported)                                    # + OpenAlex, 1 request per 100 DOIs
works["matched"].mean()                                        # coverage: share found in OpenAlex

ms.oa_rate(works, by="year", ci=True)
ms.report(works, "report.html")
```

Supported formats (the database is detected automatically):

| Database | Export format |
|---|---|
| Web of Science | Plain text (`savedrecs.txt`) or tab-delimited |
| Scopus | CSV |
| Dimensions | CSV |
| The Lens | CSV |

The export's own columns are kept with an `export_` prefix (for example
`export_cited_by_count`), so you can compare the databases. Records without a
DOI, or not found in OpenAlex, are kept with `matched = False`.

From the command line:

```bash
metascience import savedrecs.txt scopus.csv --report report.html -o works.csv
```

## Working offline with the OpenAlex snapshot

OpenAlex publishes its whole database as compressed JSON Lines files. A local
copy avoids API limits and costs. A *dated* snapshot also makes a study
exactly reproducible.

```python
works = ms.works_from_snapshot(
    "openalex-snapshot/data/works",   # folder, or a list of .gz files
    ror="0xxxxxxxx", years=(2020, 2024), types="article",
    snapshot_date="2026-11-01",       # recorded in the provenance
)
```

Reading the full snapshot takes hours. Download only the partitions you need,
or pre-filter them with your own tools.

## API keys and limits

| Source | Without a key | With a key |
|---|---|---|
| OpenAlex | Small shared daily budget; up to 10,000 results per query | Own daily budget; no result limit (cursor paging) |
| Crossref | Works (polite pool with `CROSSREF_MAILTO`) | Not needed |
| Unpaywall | E-mail required (`UNPAYWALL_EMAIL`) | Not needed |

Get a free OpenAlex key at <https://openalex.org/settings/api> and set
`OPENALEX_API_KEY`. If a query matches more than 10,000 works and there is no
key, the download stops at 10,000 with a warning, and `quality_report` shows
how many were left out.

## Representative samples

OpenAlex returns the **most cited works first**. A download capped with
`max_works` is therefore not representative. For a random sample, use:

```python
works = ms.fetch_works(ror="0xxxxxxxx", years=2024, sample=2000, seed=1)
```

The same seed always gives the same sample, and both are recorded in the
provenance.
