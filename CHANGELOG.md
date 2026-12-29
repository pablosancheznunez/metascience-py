# Changelog

## 0.9.6 (unreleased)

- Nothing is left on the computer unless you ask. The answers of OpenAlex, Crossref and Unpaywall
  were kept in a `.metascience_cache` folder wherever you worked; now they stay in memory and go
  when Python closes. To keep them between sessions, pass `cache_dir=".metascience_cache"` to the
  client, or `--cache-dir` in the command line. The old folders can be deleted.

## 0.9.5 (2026-12-29)

- When the daily budget of OpenAlex is spent, the error comes at once and says what to do. It
  used to wait up to four minutes and show the raw answer of the service.
- The website has its own front page, with a result made with the example data.

## 0.9.4 (2026-12-29)

- Excel files and paper drafts are written also with pandas 2.0; 0.9.2 and 0.9.3 failed there.
- Word drafts and `to_bibliometrix()` work when whole numbers or yes/no columns have gaps.
- The command line says what is wrong with a file or a source, instead of a Python error.
- Every push is tested with the oldest dependencies accepted.

## 0.9.3 (2026-12-29)

- `llm_vocabulary()` gave wrong figures when the table came from joining others with
  `pd.concat()` without `ignore_index=True`. Check earlier results made that way.
- `forensic_screen()`, `tortured_phrases()` and `report()` work with joined tables and with
  works that come twice.
- Networks, `integrity_network()`, `combination_novelty()`, `match_retractions()`,
  `cited_retracted()` and `oa_agreement()` work when years, DOIs or references are missing.
- `availability()` and `llm_vocabulary()` keep their columns when there is nothing to show.
- An answer of a source that is not the one expected is reported as such, not as a Python error.

## 0.9.2 (2026-12-29)

- Retracted works are back in downloads, samples and counts. OpenAlex now leaves them out
  unless asked (`include_pulled=true`), so retraction rates were 0 and the counts too low.
  Answers in the cache without them are not used again.
- `ai_methods()` finds the plurals: "neural networks", "large language models", "random
  forests". It counts more works than before.
- `lotka()` no longer gives an empty exponent with tens of thousands of authors.
- `update_notices()` works when a DOI has a comma; one of them stopped the whole request.
- `export_network()` keeps names such as "net_0.5"; "net_0.8" overwrote it.
- RIS and BibTeX exports work when a work has no year, and Excel ones when a text has control
  characters.
- Projects saved by the studio keep the type of each column, and their columns when empty.
- The studio no longer stops with data without years or without works, nor with a file that
  it cannot read: it says so.
- Exports in UTF-16 (older Web of Science) are read, and those in Windows encoding keep their
  accents.

## 0.9.1 (2026-12-28)

- `oa_rate()` leaves out the works without open access status; they were counted as open.
- Imported records with neither DOI nor title are all kept; they were merged into one.
- `match_retractions()` gives the date of the retraction, not of an earlier correction.
- `availability()` looks for whole names of repositories: "negative" is no longer read as
  EGA, nor "Israel" as SRA.
- `enrich()` gives one row per record when OpenAlex has the DOI twice.
- The funders of a work are asked for with the field that OpenAlex uses now, and DOIs with a
  comma no longer break the request.
- A cached answer cut short, or an answer that is not JSON, no longer stops the analysis.
- Error messages no longer show API keys.
- The live and dependency checks on GitHub Actions run on request, not every week.

## 0.9.0 (2026-12-22)

- **Reference data** in the studio's sidebar: update the reference tables with a
  button, without installing anything, and go back to the originals. The
  methods text names the updated tables, with their date and checksum.
- `update_catalogs()` and `reset_catalogs()` take effect at once, without
  restarting Python.
- A source that does not answer no longer stops the studio: it says so and
  keeps your data. If OpenAlex is down, your export files are loaded
  without completing them.
- The installers use the versions of the dependencies that were tested
  (`install/constraints.txt`), and the latest ones if those do not suit.
- The weekly check of the sources asks twice and opens an issue only when one
  fails two weeks in a row.

## 0.8.0 (2026-12-21)

- The studio is for writing papers:
  - **Paper draft (Word)**: methods with references, a sentence, an APA table
    and a figure for each result, limitations and data availability; figures
    as PNG (300 dpi) and SVG. The ready questions' zip carries it too.
  - **What it means and how to report it** under every result: the measure in
    plain words, a sentence to adapt and its limitations.
  - **Three-field plot** (authors, keywords, journals or other fields), as a
    figure for print.
- Imports:
  - **Search builder**: narrow an OpenAlex search by journals, institutions and
    topics picked from OpenAlex's suggestions (`suggest()`), and by several
    countries.
  - **Own spreadsheets** (`read_spreadsheet()`): any table of publications,
    with the columns guessed and checked in the studio, and a template.
  - **Import report and flow diagram**: what each export file brought, the
    overlap between databases and the duplicates removed (`import_report()`),
    and a PRISMA-style flow (`import_flow()`), drawn in the studio.
- The studio opens in English (Spanish stays in the sidebar).
- Installers for Windows and macOS are attached to every release.

## 0.7.0 (2026-12-18)

- **Ready questions** in the studio: *Map of a field*, *Paper mill signals* and
  *Impact profile* run every analysis that answers them in one click and
  download as one results pack (HTML report, Excel, Python code, methods text).
  The engine is `metascience.studio.recipes`.
- **Methods text** (`metascience.studio.methods.methods_text`): a draft
  methods section, with references, written from the recorded code; in the
  studio's Export step.
- **PubMed** (`read_pubmed`, MEDLINE format) and **bibliometrix**
  (`read_bibliometrix`, the `M` table saved as CSV or Excel) importers;
  `read_export` detects both. `to_bibliometrix()` and a studio button hand the
  data to bibliometrix and biblioshiny.
- The studio imports files of DOIs (such as scicomm studio's `dois.txt`) and
  exports the DOIs of a set.
- **MCP server** (`metascience mcp`, extra `mcp`): AI assistants load data,
  answer the ready questions and save results packs, with every step recorded
  as code (`metascience.mcp_server`).
- **Hosting**: `streamlit_app.py`, `requirements.txt` and
  `.streamlit/config.toml` let Streamlit Community Cloud host the studio.
- Fixed: impact and hijacked-journal flags no longer use a fill value that
  pandas 4 will reject.

## 0.6.0 (2026-12-18)

- **metascience studio** (`metascience app`): the web interface, rebuilt for
  people who do not program, in Spanish and English. Import from OpenAlex
  (search, institution, country), Web of Science and Scopus files, DOIs or a
  saved project; explore and filter; analyse production, open access, impact,
  collaboration, themes, citations and integrity with charts and networks;
  export to Excel, CSV, RIS, BibTeX, VOSviewer, Gephi, Pajek, an HTML report,
  the equivalent Python code and a project file. The `app` extra now includes
  openpyxl.
- `example_works()`: 500 real articles from OpenAlex to learn and teach offline.

- **Novelty and disruption** (`metascience.novelty`): `disruption()`, the CD
  index with an optional window (CD_5), `combination_novelty()`, new pairs of
  journals among a work's references, and `citation_links()`.
- **Bibliometric indicators** (`metascience.indicators`): `production()`
  (whole and fractional counts per author, institution, country or source),
  `h_index()`, `normalised_citations()` (within the set, by field, year and
  type) and `unit_impact()` (citations, h-index, MNCS, PP(top 10%), FWCI).
- **Forensics**: `text_reuse()` (near-identical abstracts of unrelated
  teams), `self_citation()`, `journal_reciprocity()` (citation cartels),
  `productivity_spikes()`, `figure_reuse()` (with the new `images` extra,
  through image-archive) and `integrity_network()`, which links flagged works
  by shared authors, citations, text and figures.
- **Retractions**: `read_retraction_watch()` reads the Retraction Watch
  database and `match_retractions()` joins it to works by DOI;
  `fetch_citing_works()` downloads the works citing a set.
- **Validation** (`metascience.validation`): `evaluate_detector()`
  (precision, recall, specificity, F1, MCC with Wilson intervals),
  `matched_controls()` and `retraction_benchmark()`.
- **Transparency** (`metascience.transparency`): `availability()` of data
  and code and `registrations()` (ClinicalTrials.gov, ISRCTN, EU CTR,
  PROSPERO, OSF, AsPredicted).
- **AI in science** (`metascience.aiscience`): `ai_methods()` and
  `llm_vocabulary()`, the excess-vocabulary estimate of Kobak et al. (2024).
- The tortured phrases catalog grows from 15 to 37 phrases.
- `metascience.texts` (`near_duplicates()`, `readability()`) is a copy of
  contentcoding's, kept in step by its `tools/sync.py`.

## 0.5.0 (2026-12-18)

- **Science mapping** (`metascience.mapping`): `frequencies()`, `bradford()`,
  `lotka()`, `cooccurrence()` (co-words and any list column, with
  association strength, cosine, Jaccard, inclusion or equivalence),
  `collaboration()`, `cocitation()`, `coupling()`, `local_citations()`,
  `historiograph()`, `clusters()` (Louvain), `thematic_map()` (Callon's
  centrality and density, four quadrants), `thematic_evolution()`,
  `three_fields()` and `export_network()` for VOSviewer, Pajek and Gephi.
- `fetch_works(search=...)` finds works by words in titles and abstracts.
- The works table gains `author_names` and `keywords`.
- networkx is now a dependency.
- New page: Science mapping.

## 0.4.0 (2026-12-18)

- **Reference tables updated without a release**: `update_catalogs()`,
  `catalog_info()`, `reset_catalogs()` and `read_catalog()`. The tortured
  phrases now live in the table `tortured_phrases.csv`; `TORTURED_PHRASES`
  is unchanged.
- The weekly live API check now really fails, and opens its issue, when a
  live test fails (the output went through `tee` without `pipefail`).
- New page: Stability and updates (versions, deprecations, tables).

## 0.3.1 (2026-12-16)

- Author ORCID in the PyPI project links and the README. No code changes since 0.3.0.

## 0.3.0 (2026-12-16)

### New

- **Forensic scientometrics** (`metascience.forensics`). Screening signals for
  human review: `forensic_screen`, `tortured_phrases` (with `load_phrases`),
  `hijacked_sources`, `affiliation_inflation`, `duplicate_titles`,
  `retraction_hotspots`, `hyperprolific_authors`, `citation_concentration`
  and `source_growth`.
- **Research practices** (`metascience.practices`): `impact_summary` (FWCI,
  top 10% and top 1% with CIs), `collaboration_summary`, `apc_summary`,
  `ai_disclosure_rate`, `topic_breakdown` and `list_breakdown` (study
  designs, SDGs, countries...).
- **Exports**: `read_export` and `read_exports` for Web of Science, Scopus,
  Dimensions and Lens; `enrich` completes them with OpenAlex by DOI.
- **Offline**: `works_from_snapshot` reads the OpenAlex snapshot.
- **Reports**: `report()` writes a self-contained HTML report.
- **Web app**: `metascience app`, with `pip install "metascience[app]"`.
- `cite()` and `metascience cite`.
- Random samples: `fetch_works(sample=..., seed=...)`.
- New columns: `fwci`, citation percentiles, APCs, AI disclosure, study
  designs, SDGs, topic/subfield/field/domain, numbers of countries and
  institutions, source id and flags (DOAJ, core, suspected hijacked), author
  and institution ids, countries, and the largest number of affiliations of
  any author.
- `fetch_works(include_abstracts=True)` rebuilds abstracts.
- CLI: `forensic`, `report`, `import`, `app` and `cite`.
- Maintenance: a weekly live-API canary that opens an issue when an API
  changes, and Dependabot.

### Changed

- Without an OpenAlex API key, downloads use basic paging (up to 10,000
  results, with a warning), because OpenAlex now requires a key for cursor
  paging. With a key, cursor paging is used as before.
- A clear error explains how to get an OpenAlex key when the API asks for one.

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
