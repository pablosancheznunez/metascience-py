# Forensic scientometrics

Forensic scientometrics uses publication and citation data to detect patterns
that **may** point to research misconduct or to the industrialised production
of fraudulent papers. Examples are paper mills, citation manipulation,
hijacked journals, hyperprolific authorship and bought affiliations.
`metascience.forensics` provides screening tools for these patterns.

!!! danger "Signals, not findings"
    Every function returns **signals for human review**. Each signal has
    innocent explanations: large consortia, genuinely productive researchers,
    legitimate multiple affiliations, metadata or author-disambiguation
    errors. Before drawing any conclusion, check the records themselves.
    Where appropriate, follow your institution's research-integrity
    procedures. Do not name individuals publicly on the basis of a screen.

## Quick screen

```python
import metascience as ms
from metascience import forensics as fx

works = ms.fetch_works(ror="0xxxxxxxx", years=2024, include_abstracts=True)
fx.forensic_screen(works)   # local checks only, no extra requests
```

`forensic_screen` lists, for each work with at least one signal, which
signals it has:

| Signal | Function | What it may indicate |
|---|---|---|
| Retracted | `ms.retracted` | Already corrected by the record |
| Suspected hijacked journal | `fx.hijacked_sources` | Publication in a clone of a legitimate journal (OpenAlex flag) |
| 5+ affiliations for one author | `fx.affiliation_inflation` | Affiliation selling to boost rankings |
| Duplicated title | `fx.duplicate_titles` | Duplicate publication, templates, salami slicing |
| Tortured phrases | `fx.tortured_phrases` | Text disguised with paraphrasing tools, typical of paper mills |

## Checks that query OpenAlex

These checks make one request per author, work or journal, so they take
longer and use more of your OpenAlex budget.

```python
# Authors with more than 72 papers in one year (one every five days),
# ignoring papers with more than 100 authors
fx.hyperprolific_authors(works, candidates=25)

# Citations concentrated in one journal, or in the work's own journal
fx.citation_concentration(works, min_citations=20, max_works=200)

# Journals whose output explodes from one year to the next
fx.source_growth(["S123", "S456"], years=(2018, 2025))

# Journals, institutions or years with significantly more retractions
fx.retraction_hotspots(works, by="source", min_n=20)
```

## Tortured phrases

Tortured phrases are nonsensical paraphrases of established terms, such as
"counterfeit consciousness" for *artificial intelligence* or "profound
learning" for *deep learning*. They are a fingerprint of paraphrasing tools
used to disguise plagiarism (Cabanac, Labbé & Magazinov, 2021). The package
ships with a small, documented sample (`fx.TORTURED_PHRASES`). For real
screening, load a fuller list:

```python
phrases = {**fx.TORTURED_PHRASES, **fx.load_phrases("my_phrases.csv")}
fx.tortured_phrases(works, phrases)
```

The file has two columns, `phrase,expected`. Lists such as those of the
Problematic Paper Screener can be exported to this format. Abstracts come
from OpenAlex and are missing for some publishers.

## Choosing thresholds

The defaults follow the literature where one exists: more than 72 papers per
year for hyperprolific authorship (Ioannidis, Klavans & Boyack, 2018). Where
none exists, they are tuned to flag a small share of ordinary output. In a
random sample of 2024 Spanish articles, 4% had an author with 5 or more
affiliations, against 11% with 4 or more. Many of the latter were normal
university + hospital + research-network combinations. Adjust the thresholds
to your field and country, and report the values you used. The provenance
record keeps them for you.

## References

- Cabanac, G., Labbé, C., & Magazinov, A. (2021). Tortured phrases: A dubious
  writing style emerging in science. *arXiv*.
  <https://doi.org/10.48550/arXiv.2107.06751>
- Ioannidis, J. P. A., Klavans, R., & Boyack, K. W. (2018). Thousands of
  scientists publish a paper every five days. *Nature*.
  <https://doi.org/10.1038/d41586-018-06185-8>
