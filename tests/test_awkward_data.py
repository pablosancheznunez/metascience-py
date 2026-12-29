"""Data and answers as they come: blanks, repeated rows and servers that fail."""

import warnings

import numpy as np
import pandas as pd
import pytest
from conftest import FakeResponse, FakeSession

import metascience as ms


def test_vocabulary_of_joined_tables():
    works = pd.DataFrame({
        "openalex_id": [f"W{i}" for i in range(300)],
        "year": [2019] * 100 + [2020] * 100 + [2024] * 100,
        "abstract": ["plain text"] * 240 + ["we delve"] * 60,
    })
    want = ms.llm_vocabulary(works, markers=["delve"])
    joined = works.set_axis(list(range(150)) * 2)  # as pd.concat leaves two downloads
    pd.testing.assert_frame_equal(ms.llm_vocabulary(joined, markers=["delve"]), want)


def test_columns_without_any_value():
    """A column that is empty in a CSV file is read as numbers."""
    works = ms.example_works()
    with warnings.catch_warnings():
        warnings.simplefilter("error", FutureWarning)
        warnings.simplefilter("error", DeprecationWarning)
        for column in ("title", "is_retracted", "has_funder", "license", "field", "doi"):
            if column not in works:
                continue
            blank = works.assign(**{column: np.nan})
            ms.forensic_screen(blank)
            ms.integrity_summary(blank)
            ms.license_breakdown(blank)
            ms.topic_breakdown(blank)
            ms.to_bibliometrix(blank)
            ms.ai_methods(blank)
            ms.quality_report(blank)
            assert ms.retracted(blank).empty or column != "is_retracted"


def test_works_that_come_twice():
    works = pd.DataFrame({"openalex_id": ["W1", "W2"], "doi": ["d1", "d2"],
                          "title": ["A counterfeit consciousness", "B"],
                          "is_retracted": [True, False],
                          "year": 2020, "source": "S"})
    out = ms.forensic_screen(pd.concat([works, works]))
    assert "retracted" in out.set_index("openalex_id").at["W1", "signals"]
    assert any("tortured" in s for s in out.set_index("openalex_id").at["W1", "signals"])
    assert out["openalex_id"].is_unique
    assert all(len(s) == len(set(s)) for s in out["signals"])


def test_networks_with_blanks(tmp_path):
    edges = pd.DataFrame({"source": ["a", None, "b"], "target": ["b", "c", None], "weight": 1.0})
    assert set(ms.clusters(edges)["node"]) == {"a", "b"}
    ms.export_network(edges, tmp_path / "n", format="pajek")
    assert "*Vertices 2" in (tmp_path / "n.net").read_text("utf-8")


def test_text_pairs_without_one_of_the_works():
    works = pd.DataFrame({"openalex_id": ["W1", "W2"], "author_ids": [["A"], ["A"]]})
    screen = pd.DataFrame({"openalex_id": ["W1"], "n_signals": [1]})
    pairs = pd.DataFrame({"work_a": ["W1", None], "work_b": ["W2", "W1"]})
    out = ms.integrity_network(screen, works, text_pairs=pairs)
    assert {"text_reuse", "shared_author"} == set(out["kind"])


def test_no_doi_in_common():
    works = pd.DataFrame({"openalex_id": ["W1"], "doi": [np.nan], "oa_status": ["gold"]})
    other = pd.DataFrame({"doi": ["10.1/x"], "found": [True], "oa_status": ["gold"]})
    assert ms.oa_agreement(works, other)[0].empty
    rw = pd.DataFrame({"doi": ["10.1/x"], "nature": ["Retraction"], "reasons": ["r"],
                       "retraction_date": ["2020-01-01"]})
    assert not ms.match_retractions(works, rw)["retracted"].any()


@pytest.mark.parametrize("payload", [[], [1], "x"])
def test_an_answer_of_another_kind_is_an_error(payload):
    def handler(url, params):
        answer = FakeResponse()
        answer._payload = payload
        return answer

    client = ms.OpenAlexClient(cache_dir=None, session=FakeSession(handler), api_key="")
    with pytest.raises(ms.OpenAlexError, match="not the one expected"):
        ms.fetch_works(years=2023, client=client)


def test_tables_without_rows_keep_their_columns():
    texts = pd.DataFrame({"unit_id": ["a"], "text": ["Data at zenodo.org"]})
    assert list(ms.availability(texts.head(0))) == list(ms.availability(texts))
    works = pd.DataFrame({"openalex_id": [f"W{i}" for i in range(120)],
                          "year": [2020] * 60 + [2024] * 60, "abstract": "we delve"})
    full = ms.llm_vocabulary(works, markers=["delve"])
    assert set(ms.llm_vocabulary(works.head(0), markers=["delve"])) == set(full)


def test_the_command_line_says_what_is_wrong(tmp_path, capsys):
    from metascience import cli

    (tmp_path / "a.csv").write_text("a,b\n1,2\n")
    (tmp_path / "a.xlsx").write_text("x")
    for name in ("a.csv", "a.xlsx", "missing.csv"):
        assert cli.main(["import", str(tmp_path / name)]) == 1
        assert "metascience: error:" in capsys.readouterr().err


def test_whole_numbers_with_gaps():
    pytest.importorskip("docx")
    from metascience.paper import Draft

    table = pd.DataFrame({"n": pd.array([1, None], dtype="Int64"),
                          "yes": pd.array([True, None], dtype="boolean").astype(object)})
    Draft("Title").table(table, "T")
