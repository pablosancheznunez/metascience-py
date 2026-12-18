# metascience studio

metascience studio is the package with a web interface, for people who do
not program. It runs on your computer, in the browser:

```bash
pip install "metascience[app]"
metascience app
```

Or, with [uv](https://docs.astral.sh/uv/), in one line and without
installing anything permanently:

```bash
uvx --from "metascience[app]" metascience app
```

The interface is in Spanish and English (choose in the sidebar) and follows
four steps. It looks like a research notebook: ink on millimetre paper, with
a highlighter that marks only integrity signals.

## 1. Import

- **Example data**: 500 articles on paper mills and tortured phrases, to
  learn without downloading anything (also `ms.example_works()` in Python).
- **Search OpenAlex**: words in titles and abstracts, years and type; the
  most cited works or a random sample.
- **Institution or country**: a ROR id or a country code.
- **Files**: exports from Web of Science (plain text or tab-delimited),
  Scopus, Dimensions and The Lens (CSV), PubMed (PubMed/MEDLINE format,
  `.nbib` or `.txt`) and the `M` table of bibliometrix saved from R (CSV or
  Excel); several at once, deduplicated and completed with OpenAlex by DOI.
- **List of DOIs**: paste them, one per line, or upload a file of DOIs, such
  as the `dois.txt` that scicomm studio writes with the research cited in a
  corpus of posts.
- **Open a project** saved earlier.

## 2. Explore

Size of the set, works per year, a table you can filter by words, years and
type (and keep only the filtered works), and the quality of the metadata.

## 3. Analyse

### Answer a question

At the top of the page, three ready questions run every analysis that
answers them in one click:

| Question | What it runs |
| --- | --- |
| Map of a field | Top sources, authors and countries; Bradford and Lotka; open access per year; thematic map; co-word and co-citation networks with their clusters |
| Paper mill signals | Integrity per year, forensic screen, self-citation, journals citing each other, output spikes |
| Impact profile | Normalised impact per year; impact of institutions, countries and authors; open access; collaboration |

Steps the data cannot support (no references, say) are skipped and named.
**Download the answer** gives one zip with a report (HTML), every table
(Excel), the Python code that repeats the analysis and a draft of the methods
section with its references. In Python the same engine is
`metascience.studio.recipes`.

### The tabs

| Tab | What it shows |
| --- | --- |
| Production | Top sources, authors, keywords and countries; Bradford's and Lotka's laws |
| Open access | Status per year, open access rate with intervals, licences, APCs |
| Impact | Field-normalised impact (FWCI), most cited works within the set, historiograph |
| Collaboration | Team size and international collaboration; networks of countries, institutions or authors |
| Themes | Thematic map (motor, niche, basic, emerging themes), co-word network, thematic evolution |
| Citations | Co-citation (the intellectual base) and bibliographic coupling (the research front) |
| Integrity | Retractions, ORCID and funding per year; forensic screen |

Networks are coloured by cluster (Louvain) and can be downloaded for
VOSviewer, Gephi or Pajek.

## 4. Export

- **Excel** with the works and every table you computed, **CSV**, **RIS**
  (Zotero, EndNote, Mendeley, review tools), **BibTeX**, and the table `M` of
  **bibliometrix** (in R: `M <- read.csv("..._M.csv")`, then
  `biblioAnalysis(M)` or biblioshiny's analyses).
- **The DOIs**, for scicomm studio or other tools.
- **Networks** for VOSviewer, Gephi and Pajek.
- **HTML report** with every indicator, provenance and citation.
- **Methods text**: a draft of the methods section of your paper, written
  from what you did (sources, indicators, laws, networks, clustering), with
  the version of the package, the date and every reference. Check it and add
  what only you know (`metascience.studio.methods.methods_text`).
- **Python code**: the studio writes, step by step, the code of everything
  you did. Run it to get the same results, share it with a paper, or use it to
  learn the package.
- **Project**: the data and the code in one file, to continue another day.

The functions the studio uses to write these files are in
`metascience.studio.exports` and `metascience.studio.charts`, for use in
notebooks too.

## Online

The repository has what [Streamlit Community Cloud](https://streamlit.io/cloud)
needs to host the studio (`streamlit_app.py`, `requirements.txt` and
`.streamlit/config.toml`): it always installs the version released on PyPI.
A hosted studio suits teaching and quick looks; for your own data, run it on
your computer, where nothing leaves it.
