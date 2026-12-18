# metascience studio

metascience studio is the package with a web interface, for people who do
not program. It runs on your computer, in the browser:

```bash
pip install "metascience[app]"
metascience app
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
- **Web of Science or Scopus files**: one or several exports, completed with
  OpenAlex by DOI.
- **List of DOIs**: paste them, one per line.
- **Open a project** saved earlier.

## 2. Explore

Size of the set, works per year, a table you can filter by words, years and
type (and keep only the filtered works), and the quality of the metadata.

## 3. Analyse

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
  (Zotero, EndNote, Mendeley, review tools) and **BibTeX**.
- **Networks** for VOSviewer, Gephi and Pajek.
- **HTML report** with every indicator, provenance and citation.
- **Python code**: the studio writes, step by step, the code of everything
  you did. Run it to get the same results, share it with a paper, or use it to
  learn the package.
- **Project**: the data and the code in one file, to continue another day.

The functions the studio uses to write these files are in
`metascience.studio.exports` and `metascience.studio.charts`, for use in
notebooks too.
