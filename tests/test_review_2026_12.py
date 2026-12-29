"""Bugs found by reading the modules again (December 2026)."""

import math

import pandas as pd
import pytest
from conftest import FakeSession

import metascience as ms


@pytest.mark.parametrize(
    ("title", "family", "term"),
    [
        ("Deep neural networks for X", "deep_learning", "neural network"),
        ("Large language models in Y", "llm", "large language model"),
        ("Random forests", "machine_learning", "random forest"),
        ("Modelos de lenguaje", "llm", "modelos de lenguaje"),
        ("LLMs", "llm", "llm"),
    ],
)
def test_ai_methods_in_the_plural(title, family, term):
    row = ms.ai_methods(pd.DataFrame({"openalex_id": ["a"], "title": [title]})).iloc[0]
    assert row[family] and row["terms"] == term


def test_lotka_with_many_authors():
    works = pd.DataFrame({"author_ids": [[f"a{i}" for i in range(25000)], ["a1", "a2"], ["a1"]]})
    out = ms.lotka(works)
    assert math.isfinite(out.attrs["beta"]) and out["expected"].notna().all()


def test_networks_with_a_number_after_a_point(tmp_path):
    edges = pd.DataFrame({"source": ["a"], "target": ["b"], "weight": [1.0]})
    names = [
        ms.export_network(edges, tmp_path / n, format="pajek")[0].name
        for n in ("net_0.5", "net_0.8", "map.net")
    ]
    assert names == ["net_0.5.net", "net_0.8.net", "map.net"]


def test_notices_of_a_doi_with_a_comma():
    asked = []

    def handler(url, params):
        asked.append(url)
        if url.endswith("/works"):
            assert params["filter"] == "updates:10.1000/plain"
            return {"message": {"items": [], "next-cursor": None}}
        notice = {"DOI": "10.1000/N", "type": "retraction", "label": "Retraction",
                  "source": "publisher", "updated": {"date-parts": [[2022, 5, 1]]}}  # fmt: skip
        return {"message": {"DOI": "10.1000/a,b", "updated-by": [notice]}}

    client = ms.CrossrefClient(cache_dir=None, session=FakeSession(handler))
    out = ms.update_notices(["10.1000/a,b", "10.1000/plain"], client=client)
    assert asked[0].endswith("/works/10.1000%2Fa%2Cb")
    assert out[["doi", "update_type", "notice_doi"]].values.tolist() == [
        ["10.1000/a,b", "retraction", "10.1000/n"]
    ]
