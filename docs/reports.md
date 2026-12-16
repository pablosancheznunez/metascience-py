# Reports and web app

## One-call HTML report

```python
import metascience as ms

ms.report(ror="0xxxxxxxx", years=(2020, 2024), types="article", path="report.html")
# or, from a table you already have:
ms.report(works, "report.html", title="My university, 2020-2024")
```

The report is a single HTML file that you can e-mail or publish. It contains:

- data quality;
- open access, with confidence intervals and licences;
- field-normalized impact;
- collaboration;
- research integrity;
- estimated APCs;
- declared use of AI;
- fields, study designs and SDGs;
- the forensic screen;
- the full provenance record;
- how to cite the package.

From the command line:

```bash
metascience report --ror 0xxxxxxxx --years 2020-2024 --type article -o report.html
```

## Web app

For colleagues who do not program:

```bash
pip install "metascience[app]"
metascience app
```

The app opens in the browser. Enter a ROR id or a country code and the years.
It shows every indicator in tabs and lets you download the data and the
report.

## Citing

```python
print(ms.cite())           # text
print(ms.cite("bibtex"))   # BibTeX
```

Every report and the app print the citation with the DOI and version.
