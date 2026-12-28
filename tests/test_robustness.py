"""Cases that gave wrong numbers or stopped an analysis."""

import json

import pandas as pd
import pytest
import requests

import metascience as ms
from metascience import importers
from metascience.integrity import match_retractions
from metascience.openalex import OpenAlexClient, OpenAlexError, build_filter


class Answer:
    status_code = 200
    headers: dict = {}
    text = ""

    def __init__(self, data=None):
        self.data = data

    def json(self):
        if self.data is None:
            raise requests.exceptions.JSONDecodeError("Expecting value", "<html>", 0)
        return self.data


class Session:
    def __init__(self, *answers):
        self.headers = {}
        self.answers = list(answers)

    def get(self, url, params=None, timeout=None):
        answer = self.answers.pop(0)
        if isinstance(answer, str):
            raise requests.ConnectionError(answer)
        return answer


def test_a_cached_answer_cut_short_is_asked_again(tmp_path):
    client = OpenAlexClient(session=Session(Answer({"results": [1]})), cache_dir=tmp_path)
    path = client._cache_path("works", {})
    path.write_text('{"_retr', encoding="utf-8")
    assert client.get("works", {})["results"] == [1]
    assert json.loads(path.read_text(encoding="utf-8"))["data"] == {"results": [1]}
    assert [f.name for f in tmp_path.iterdir()] == [path.name]


def test_an_answer_that_is_not_json_is_tried_again(monkeypatch):
    monkeypatch.setattr("metascience._http.time.sleep", lambda s: None)
    ok = OpenAlexClient(session=Session(Answer(), Answer({"results": []})), cache_dir=None)
    assert ok.get("works", {}) == {"results": []}
    bad = OpenAlexClient(session=Session(Answer()), cache_dir=None, max_retries=1)
    with pytest.raises(OpenAlexError, match="not JSON"):
        bad.get("works", {})


def test_the_api_key_is_not_in_the_error():
    session = Session("Max retries exceeded with url: /works?filter=x&api_key=SECRET (Caused by x)")
    client = OpenAlexClient(api_key="SECRET", session=session, cache_dir=None, max_retries=1)
    with pytest.raises(OpenAlexError) as e:
        client.get("works", {})
    assert "SECRET" not in str(e.value) and "Caused by x" in str(e.value)


def test_works_without_a_status_do_not_count_as_open():
    works = pd.DataFrame({"oa_status": ["closed", "gold", None, None],
                          "year": [2020, 2020, 2020, 2021]})  # fmt: skip
    assert ms.oa_rate(works) == 0.5
    assert ms.oa_rate(works, ci=True).loc["all", "n"] == ms.oa_breakdown(works).loc["all", "n"] == 2
    assert ms.oa_rate(works, by="year").to_dict() == {2020: 0.5}


def test_records_without_doi_or_title_are_all_kept(tmp_path):
    path = tmp_path / "scopus.csv"
    path.write_text(
        "Authors,Title,Year,Source title,Cited by,DOI,EID\n"
        "A,,2020,J,1,,e1\nB,,2021,K,1,,e2\nC,Same,2022,L,1,,e3\nD,same,2022,L,1,,e4\n",
        encoding="utf-8",
    )
    assert len(importers.read_exports([path])) == 3
    report = importers.import_report([path, path]).iloc[0]
    assert (report["duplicates_within"], report["shared"], report["only_here"]) == (1, 1, 2)


def test_enrich_gives_one_row_per_record():
    class Twice(OpenAlexClient):
        def iter_works(self, *args, **kwargs):
            return iter([{"id": f"https://openalex.org/W{i}", "doi": "https://doi.org/10.1/a"}
                         for i in (1, 2)])  # fmt: skip

    out = importers.enrich(pd.DataFrame({"doi": ["10.1/a"], "title": ["t"]}),
                           client=Twice(cache_dir=None))  # fmt: skip
    assert out["openalex_id"].tolist() == ["W1"]


def test_a_doi_with_a_comma_is_quoted():
    assert build_filter({"doi": ["10.1/a,b", "10.1/c"]}) == 'doi:"10.1/a,b"|10.1/c'


def test_retraction_date_is_that_of_the_retraction():
    works = pd.DataFrame({"openalex_id": ["W1", "W2"], "doi": ["10.1/a", "10.1/b"]})
    rw = pd.DataFrame({
        "doi": ["10.1/a", "10.1/a", "10.1/b"],
        "nature": ["Correction", "Retraction", "Correction"],
        "reasons": ["x", "y", "z"],
        "retraction_date": ["2015-01-01", "2020-01-01", "2016-01-01"],
    })  # fmt: skip
    out = match_retractions(works, rw)
    assert out["retracted"].tolist() == [True, False]
    assert out.loc[0, "retraction_date"] == "2020-01-01" and pd.isna(out.loc[1, "retraction_date"])


def test_repository_names_are_whole_words():
    out = ms.availability([
        "Data are available upon reasonable request. Results were negative.",
        "Data are not publicly available for legal reasons in Israel.",
        "Data on synapse density are available upon request.",
        "Data were deposited in the SRA.",
        "Data are available at https://zenodo.org/records/1.",
    ])  # fmt: skip
    assert out["data"].tolist() == ["on_request", "not_shared", "on_request", "open", "open"]
