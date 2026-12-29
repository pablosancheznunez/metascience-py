import io
import zipfile

import pandas as pd
import pytest

import metascience as ms
from metascience.studio.exports import (
    flat,
    load_project,
    network_zip,
    save_project,
    script,
    to_bibtex,
    to_excel,
    to_ris,
)


def test_example_works() -> None:
    w = ms.example_works()
    assert len(w) == 500 and {"openalex_id", "referenced_works", "keywords"} <= set(w.columns)
    assert w.attrs["provenance"]["source"].startswith("OpenAlex")


def test_files() -> None:
    w = ms.example_works().head(5)
    assert flat(w)["author_names"].map(lambda v: isinstance(v, str)).all()
    ris = to_ris(w)
    assert ris.count("ER  - ") == 5 and "TY  - JOUR" in ris
    assert to_bibtex(w).count("@article{") == 5
    edges = ms.cooccurrence(ms.example_works(), top=20)
    names = zipfile.ZipFile(io.BytesIO(network_zip(edges, "gephi"))).namelist()
    assert sorted(names) == ["network_edges.csv", "network_nodes.csv"]


def test_project_round_trip() -> None:
    w = ms.example_works().head(20)
    code = ["works = ms.example_works()", "works = works.head(20)"]
    back, code_back, meta = load_project(save_project(w, code, settings={"label": "x"}))
    assert len(back) == 20 and code_back == code and meta["settings"]["label"] == "x"
    assert list(back["author_ids"].iloc[0]) == list(w["author_ids"].iloc[0])
    assert "import metascience as ms" in script(code)


def test_script_runs() -> None:
    code = ["works = ms.example_works()", 'top = ms.frequencies(works, "keywords", top=5)']
    scope: dict = {}
    exec(script(code), scope)  # noqa: S102
    assert isinstance(scope["top"], pd.DataFrame) and len(scope["top"]) == 5


def test_excel() -> None:
    pytest.importorskip("openpyxl")
    w = ms.example_works().head(5)
    xlsx = to_excel({"works": w, "freq": ms.frequencies(w, "keywords")})
    assert zipfile.is_zipfile(io.BytesIO(xlsx))


def awkward() -> pd.DataFrame:
    """A work without a year, and one whose title has a line break and a control character."""
    return ms.works_to_frame([
        {"id": "https://openalex.org/W1", "title": "A"},
        {"id": "https://openalex.org/W2", "title": "B\nb \x0bc", "publication_year": 2020},
    ])  # fmt: skip


def test_references_of_works_without_a_year() -> None:
    ris = to_ris(awkward())
    assert ris.count("PY  - ") == 1 and "TI  - B b c\n" in ris
    assert to_bibtex(awkward()).count("year = ") == 1


def test_excel_with_control_characters() -> None:
    pytest.importorskip("openpyxl")
    xlsx = to_excel({"works": awkward(), "Works": awkward()})
    assert len(pd.read_excel(io.BytesIO(xlsx), sheet_name=None)) == 2


def test_projects_keep_the_types() -> None:
    w = awkward()
    back, _, _ = load_project(save_project(w, []))
    assert list(back.columns) == list(w.columns)
    assert str(back["year"].dtype) == "Int64" and str(back["is_retracted"].dtype) == "boolean"
    assert list(load_project(save_project(w.iloc[:0], []))[0].columns) == list(w.columns)
