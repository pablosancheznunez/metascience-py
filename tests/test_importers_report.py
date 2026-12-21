import gzip
import json

import pandas as pd
import pytest
from conftest import FakeSession

import metascience as ms
from metascience.cli import main
from metascience.importers import detect_database

WOS_TXT = """FN Clarivate Analytics Web of Science
VR 1.0
PT J
AU Smith, J
   Garcia, M
TI A study of open access
   in Spain
SO JOURNAL A
PY 2023
DI 10.1000/ABC.1
TC 5
UT WOS:000001
ER

PT J
AU Lone, A
TI Untitled without DOI
SO JOURNAL B
PY 2022
TC 0
UT WOS:000002
ER

EF
"""

SCOPUS_CSV = (
    "Authors,Author full names,Title,Year,Source title,Cited by,DOI,Document Type,Source,EID\n"
    '"Smith J.; Garcia M.","x","A study of open access in Spain",2023,"Journal A",7,'
    '10.1000/abc.1,Article,Scopus,2-s2.0-1\n'
    '"Doe J.","x","Another paper",2024,"Journal C",1,10.1000/abc.4,Article,Scopus,2-s2.0-2\n'
)

DIMENSIONS_CSV = (
    '"About the data: Exported on Dec 16, 2026."\n'
    "Rank,Publication ID,DOI,Title,Source title,PubYear,Times cited,Authors,Publication Type\n"
    '1,pub.1,10.1000/abc.3,"Green preprint",Repository B,2024,0,"Roe, R",preprint\n'
)

LENS_CSV = (
    "Lens ID,Title,Publication Year,Publication Type,Source Title,Author/s,DOI,"
    "Citing Works Count\n"
    '000-1,"Gold article",2023,journal article,Journal A,"Smith J; Garcia M",'
    "https://doi.org/10.1000/abc.1,10\n"
)


def write(tmp_path, name, text):
    f = tmp_path / name
    f.write_text(text, encoding="utf-8")
    return f


@pytest.mark.parametrize("name,text,database", [
    ("savedrecs.txt", WOS_TXT, "wos"),
    ("scopus.csv", SCOPUS_CSV, "scopus"),
    ("dimensions.csv", DIMENSIONS_CSV, "dimensions"),
    ("lens.csv", LENS_CSV, "lens"),
])
def test_detect_and_read(tmp_path, name, text, database):
    f = write(tmp_path, name, text)
    assert detect_database(f.read_text(encoding="utf-8")) == database
    df = ms.read_export(f)
    assert list(df.columns) == list(ms.importers.EXPORT_COLUMNS)
    assert (df["database"] == database).all()
    assert df["doi"].iloc[0].startswith("10.1000/abc.")


def test_wos_plaintext_details(tmp_path):
    df = ms.read_export(write(tmp_path, "w.txt", WOS_TXT))
    first = df.iloc[0]
    assert first["title"] == "A study of open access in Spain"
    assert first["n_authors"] == 2 and first["year"] == 2023 and first["cited_by_count"] == 5
    assert pd.isna(df.iloc[1]["doi"])


def test_wos_tab_delimited(tmp_path):
    text = "PT\tAU\tTI\tSO\tPY\tDI\tTC\tUT\nJ\tSmith, J; Roe, R\tT\tSO\t2021\t10.1/X\t3\tWOS:1\n"
    df = ms.read_export(write(tmp_path, "w.tsv", text))
    assert df.iloc[0]["doi"] == "10.1/x" and df.iloc[0]["n_authors"] == 2


def test_unknown_format(tmp_path):
    with pytest.raises(ValueError):
        ms.read_export(write(tmp_path, "x.csv", "a,b\n1,2\n"))


def test_read_exports_dedupes(tmp_path):
    files = [write(tmp_path, "w.txt", WOS_TXT), write(tmp_path, "s.csv", SCOPUS_CSV)]
    df = ms.read_exports(files)
    assert sorted(df["doi"].dropna()) == ["10.1000/abc.1", "10.1000/abc.4"]
    assert len(df) == 3   # + the WoS record without DOI


def test_enrich(tmp_path, pages):
    all_works = [w for p in pages for w in p["results"]]

    def handler(url, params):
        wanted = params["filter"].removeprefix("doi:").split("|")
        res = [w for w in all_works if (w.get("doi") or "").lower().removeprefix(
            "https://doi.org/") in wanted]
        return {"meta": {"count": len(res), "next_cursor": None}, "results": res}

    c = ms.OpenAlexClient(cache_dir=None, session=FakeSession(handler), api_key="")
    exported = ms.read_exports([write(tmp_path, "w.txt", WOS_TXT),
                                write(tmp_path, "s.csv", SCOPUS_CSV)])
    out = ms.enrich(exported, client=c)
    assert out["matched"].tolist().count(True) == 2
    assert {"export_title", "export_database", "oa_status", "fwci"} <= set(out.columns)
    assert ms.provenance(out)["query"]["matched"] == 2
    with pytest.raises(ValueError):
        ms.enrich(exported, batch_size=500, client=c)


def test_snapshot(tmp_path, pages):
    folder = tmp_path / "works" / "updated_date=2026-11-01"
    folder.mkdir(parents=True)
    with gzip.open(folder / "part_000.gz", "wt", encoding="utf-8") as fh:
        for p in pages:
            for w in p["results"]:
                fh.write(json.dumps(w) + "\n")
    df = ms.works_from_snapshot(tmp_path, ror="012345678", years=2023,
                                snapshot_date="2026-11-01")
    assert sorted(set(df["openalex_id"])) == ["W1", "W2"]
    assert ms.provenance(df)["snapshot_date"] == "2026-11-01"
    assert len(ms.works_from_snapshot(tmp_path, types="preprint")) == 1


def test_report(tmp_path, pages):
    works = ms.works_to_frame((w for p in pages for w in p["results"]), include_abstracts=True)
    works.attrs["provenance"] = {"source": "OpenAlex", "query": {"filter": "test"}}
    path = ms.report(works, tmp_path / "r.html", title="Test <report>")
    html = path.read_text(encoding="utf-8")
    for section in ("Data quality", "Open access", "Citation impact", "Collaboration",
                    "Research integrity", "Article processing charges", "Declared use of AI",
                    "Forensic screening", "Provenance", "How to cite"):
        assert section in html
    assert "Test &lt;report&gt;" in html
    assert "10.5281/zenodo.25287026" in html
    assert "counterfeit consciousness" in html


def test_cite():
    assert "10.5281/zenodo.25287026" in ms.cite()
    assert ms.cite("bibtex").startswith("@software{metascience")
    assert ms.__version__ in ms.cite("bibtex")
    with pytest.raises(ValueError):
        ms.cite("mla")


def test_cli_cite_and_import(tmp_path, capsys, monkeypatch, pages):
    assert main(["cite"]) == 0
    assert "zenodo" in capsys.readouterr().out
    import metascience.cli as cli

    real = cli.OpenAlexClient
    all_works = [w for p in pages for w in p["results"]]

    def handler(url, params):
        return {"meta": {"count": 1, "next_cursor": None}, "results": all_works[:1]}

    monkeypatch.setattr(cli, "OpenAlexClient",
                        lambda **kw: real(api_key="", cache_dir=None,
                                          session=FakeSession(handler)))
    f = write(tmp_path, "s.csv", SCOPUS_CSV)
    out_csv = tmp_path / "enriched.csv"
    report_html = tmp_path / "rep.html"
    assert main(["import", str(f), "-o", str(out_csv), "--report", str(report_html)]) == 0
    assert out_csv.exists() and report_html.exists()
    assert "1 of 2 records found" in capsys.readouterr().out


PUBMED_NBIB = """PMID- 35000001
OWN - NLM
DP  - 2022 Mar 3
TI  - Paper mills and the integrity of the
      biomedical literature.
LID - 10.1000/abc.1 [doi]
FAU - Smith, John
AU  - Smith J
FAU - Garcia, Maria
AU  - Garcia M
PT  - Journal Article
PT  - Review
JT  - Journal A
TA  - J A

PMID- 35000002
DP  - 2021
TI  - No DOI here.
AU  - Lone A
PT  - Letter
JT  - Journal B
"""


def test_read_pubmed(tmp_path):
    f = write(tmp_path, "pubmed.nbib", PUBMED_NBIB)
    out = ms.read_pubmed(f)
    assert detect_database(PUBMED_NBIB) == "pubmed"
    assert list(out["record_id"]) == ["35000001", "35000002"]
    first = out.iloc[0]
    assert first["doi"] == "10.1000/abc.1" and first["year"] == 2022 and first["n_authors"] == 2
    assert first["title"].endswith("biomedical literature.") and first["type"] == "Journal Article"
    assert first["source"] == "Journal A" and pd.isna(out.iloc[1]["doi"])
    assert ms.read_export(f)["database"].eq("pubmed").all()


def test_bibliometrix_round_trip(tmp_path):
    works = ms.example_works().head(20)
    m = ms.to_bibliometrix(works)
    assert {"AU", "TI", "SO", "PY", "DI", "TC", "DE", "CR", "DB", "SR"} <= set(m.columns)
    assert m.loc[0, "AU"] == "CHRISTOPHER J" and m["DB"].eq("OPENALEX").all()
    f = tmp_path / "M.csv"
    m.to_csv(f, index=False)
    back = ms.read_bibliometrix(f)
    assert ms.read_export(f)["database"].eq("bibliometrix").all()  # detected
    expected = works["doi"].map(ms.importers.normalize_doi).dropna().tolist()
    assert back["doi"].dropna().tolist() == expected
    assert list(back["year"]) == list(works["year"])
    assert list(back["n_authors"]) == works["author_names"].map(len).tolist()
    pytest.importorskip("openpyxl")
    m.to_excel(tmp_path / "M.xlsx", index=False)
    assert len(ms.read_export(tmp_path / "M.xlsx")) == 20


def test_import_report_and_flow(tmp_path):
    files = [write(tmp_path, "w.txt", WOS_TXT), write(tmp_path, "s.csv", SCOPUS_CSV)]
    report = ms.import_report(files)
    assert list(report["database"]) == ["wos", "scopus"]
    parts = report["shared"] + report["only_here"] + report["duplicates_within"]
    assert (parts == report["records"]).all()
    flow = ms.import_flow(files).set_index("step")["n"]
    assert flow["identified"] == report["records"].sum()
    assert flow["unique records"] == 3
    assert flow["identified"] - flow["duplicates removed"] == flow["unique records"]
