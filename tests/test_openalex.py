import json

import pandas as pd
import pytest
from conftest import FakeResponse, FakeSession, works_handler

from metascience import (
    OpenAlexClient,
    OpenAlexError,
    count_works,
    fetch_works,
    integrity_summary,
    provenance,
)
from metascience.forensics import source_growth
from metascience.openalex import COLUMNS, build_filter, make_filters, normalize_ror

ROR = "https://ror.org/012345678"


def test_build_filter():
    assert build_filter({"publication_year": (2020, 2024)}) == "publication_year:2020-2024"
    assert build_filter({"type": ["article", "review"]}) == "type:article|review"
    assert build_filter({"is_oa": True, "x": None}) == "is_oa:true"


def test_normalize_ror():
    assert normalize_ror("012345678") == ROR
    assert normalize_ror("ror.org/012345678") == ROR
    assert normalize_ror(ROR + "/") == ROR


def test_make_filters_excludes_paratext_by_default():
    assert make_filters(years=2024) == {"publication_year": 2024, "is_paratext": False}
    assert "is_paratext" not in make_filters(years=2024, exclude_paratext=False)
    assert make_filters(years=[2020, 2024])["publication_year"] == (2020, 2024)
    with pytest.raises(ValueError):
        make_filters()


def test_fetch_works_pages_and_dedupes(client):
    df = fetch_works(ror="012345678", years=(2023, 2024), client=client)
    assert list(df.columns) == list(COLUMNS)
    assert df["openalex_id"].tolist() == ["W1", "W2", "W3", "W4"]
    calls = client.session.calls
    assert [c["params"]["page"] for c in calls] == [1, 2]   # basic paging without a key
    assert calls[0]["params"]["filter"] == (
        f"authorships.institutions.ror:{ROR},publication_year:2023-2024,is_paratext:false"
    )
    assert "api_key" not in calls[0]["params"]
    assert "referenced_works" not in calls[0]["params"]["select"]


def test_provenance_recorded(client):
    df = fetch_works(years=2023, client=client)
    prov = provenance(df)
    assert prov["source"] == "OpenAlex"
    assert prov["total_results"] == 5
    assert prov["n_rows"] == 4
    assert "is_paratext:false" in prov["query"]["filter"]
    assert prov["retrieved"] and prov["metascience_version"]


def test_flattened_values(works):
    w1 = works.set_index("openalex_id").loc["W1"]
    assert w1["doi"] == "10.1000/abc.1"
    assert w1["n_authors"] == 2 and w1["n_authors_orcid"] == 1
    assert bool(w1["has_funder"]) and w1["license"] == "cc-by"
    assert pd.isna(works.set_index("openalex_id").loc["W2", "source"])


def test_include_references(client):
    df = fetch_works(years=2023, include_references=True, client=client)
    assert "referenced_works" in client.session.calls[0]["params"]["select"]
    assert df.set_index("openalex_id").loc["W1", "referenced_works"] == ["W100", "W101"]
    assert df.set_index("openalex_id").loc["W3", "referenced_works"] == []


def test_max_works(client):
    df = fetch_works(years=2023, max_works=2, client=client)
    assert len(df) == 2
    assert len(client.session.calls) == 1


def test_needs_some_filter(client):
    with pytest.raises(ValueError):
        fetch_works(client=client)


def test_api_key_sent_but_not_cached(pages, tmp_path):
    session = FakeSession(works_handler(pages))
    c = OpenAlexClient(api_key="secret", cache_dir=tmp_path, session=session)
    fetch_works(years=2023, client=c)
    assert session.calls[0]["params"]["api_key"] == "secret"
    for f in tmp_path.iterdir():
        assert "secret" not in f.read_text(encoding="utf-8")


def test_api_key_from_env(monkeypatch):
    monkeypatch.setenv("OPENALEX_API_KEY", "from-env")
    assert OpenAlexClient(cache_dir=None).api_key == "from-env"


def test_cache_reused_and_keeps_retrieval_time(pages, tmp_path):
    session = FakeSession(works_handler(pages))
    c = OpenAlexClient(cache_dir=tmp_path, session=session, api_key="")
    first = fetch_works(years=2023, client=c)
    n_calls = len(session.calls)
    second = fetch_works(years=2023, client=c)
    assert len(session.calls) == n_calls
    assert first.equals(second)
    assert provenance(first)["retrieved"] == provenance(second)["retrieved"]


def test_cache_from_version_01_still_read(tmp_path):
    c = OpenAlexClient(cache_dir=tmp_path, api_key="",
                       session=FakeSession(lambda u, p: pytest.fail("should use cache")))
    path = c._cache_path("works", {"x": 1})
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"results": [], "meta": {"count": 0}}), encoding="utf-8")
    assert c.get("works", {"x": 1})["meta"]["count"] == 0
    assert c.last_retrieved


def test_max_age_expires_cache(pages, tmp_path):
    session = FakeSession(works_handler(pages))
    c = OpenAlexClient(cache_dir=tmp_path, session=session, api_key="", max_age=-1)
    fetch_works(years=2023, client=c)
    n_calls = len(session.calls)
    fetch_works(years=2023, client=c)
    assert len(session.calls) == 2 * n_calls


def test_retries_then_succeeds(pages):
    session = FakeSession(works_handler(pages), fail_first=2)
    c = OpenAlexClient(cache_dir=None, session=session, api_key="")
    assert len(fetch_works(years=2023, client=c)) == 4


def test_retry_after_header(pages, monkeypatch):
    waits = []
    monkeypatch.setattr("metascience._http.time.sleep", waits.append)
    answers = iter([FakeResponse({}, 429, {"Retry-After": "7"})])

    def handler(url, params):
        return next(answers, None) or works_handler(pages)(url, params)

    c = OpenAlexClient(cache_dir=None, session=FakeSession(handler), api_key="")
    fetch_works(years=2023, client=c)
    assert waits == [7]


def test_spent_budget_is_explained_without_waiting(pages, monkeypatch, tmp_path):
    waits = []
    monkeypatch.setattr("metascience._http.time.sleep", waits.append)
    monkeypatch.delenv("OPENALEX_API_KEY", raising=False)
    session = FakeSession(lambda url, params: FakeResponse({}, 429, {"Retry-After": "10617"}))
    c = OpenAlexClient(cache_dir=tmp_path, session=session)
    expected = "OPENALEX_API_KEY.*already received are kept.*read_export"
    with pytest.raises(OpenAlexError, match=expected):
        fetch_works(years=2023, client=c)
    assert len(session.calls) == 1 and waits == []
    c = OpenAlexClient(cache_dir=None, session=session, api_key="secret")
    with pytest.raises(OpenAlexError, match="budget of your key is spent") as e:
        fetch_works(years=2023, client=c)
    assert "secret" not in str(e.value) and "kept" not in str(e.value)


def test_client_error_not_retried(pages):
    session = FakeSession(works_handler(pages), fail_first=10, status=400)
    c = OpenAlexClient(cache_dir=None, session=session, api_key="")
    with pytest.raises(OpenAlexError):
        fetch_works(years=2023, client=c)
    assert len(session.calls) == 1


def test_count_works_uses_group_by():
    def handler(url, params):
        assert params["group_by"] == "type"
        return {"meta": {"count": 7}, "group_by": [
            {"key": "article", "key_display_name": "article", "count": 5},
            {"key": "review", "key_display_name": "review", "count": 2},
        ]}

    c = OpenAlexClient(cache_dir=None, session=FakeSession(handler), api_key="")
    counts = count_works("type", years=2024, client=c)
    assert counts.to_dict() == {"article": 5, "review": 2}
    assert provenance(counts)["total_results"] == 7


@pytest.mark.live
def test_live_openalex(tmp_path):
    c = OpenAlexClient(cache_dir=tmp_path)
    df = fetch_works(years=2024, types="article", max_works=5, client=c)
    assert len(df) == 5
    assert df["oa_status"].notna().all()
    counts = count_works("open_access.oa_status", years=2024, types="article", client=c)
    assert counts.sum() > 1_000_000


def test_cursor_paging_with_key(pages):
    session = FakeSession(works_handler(pages))
    c = OpenAlexClient(cache_dir=None, session=session, api_key="k")
    assert len(fetch_works(years=2023, client=c)) == 4
    assert [x["params"]["cursor"] for x in session.calls] == ["*", "page2", "page3"]


def test_basic_paging_limit_warns(monkeypatch):
    import metascience.openalex as oa

    monkeypatch.setattr(oa, "MAX_BASIC_PAGING", 2)

    def handler(url, params):
        n = params["page"]
        return {"meta": {"count": 10}, "results": [{"id": f"https://openalex.org/W{n}{i}"}
                                                    for i in range(2)]}

    c = OpenAlexClient(cache_dir=None, session=FakeSession(handler), api_key="")
    with pytest.warns(UserWarning, match="API key"):
        df = oa.works_to_frame(c.iter_works({"publication_year": 2023}, per_page=2))
    assert len(df) == 2


def test_401_explains_api_key(pages):
    session = FakeSession(works_handler(pages), fail_first=1, status=401)
    c = OpenAlexClient(cache_dir=None, session=session, api_key="")
    with pytest.raises(OpenAlexError, match="openalex.org/settings/api"):
        fetch_works(years=2023, client=c)


def test_random_sample_uses_page_paging(pages):
    session = FakeSession(works_handler(pages))
    c = OpenAlexClient(cache_dir=None, session=session, api_key="k")
    df = fetch_works(years=2023, sample=5, seed=7, client=c)
    params = session.calls[0]["params"]
    assert params["sample"] == 5 and params["seed"] == 7 and "cursor" not in params
    assert provenance(df)["query"]["order"] == "random sample"
    with pytest.raises(ValueError):
        fetch_works(years=2023, sample=20_000, client=c)


def test_fetch_works_search_filter(client):
    df = fetch_works(years=2023, search='"paper mill"', client=client)
    assert "title_and_abstract.search:\"paper mill\"" in client.session.calls[0]["params"]["filter"]
    assert {"author_names", "keywords"} <= set(df.columns)


def _openalex_with_a_retracted_work(url, params):
    """Like OpenAlex: the retracted work is left out unless ``include_pulled=true``."""
    works = [{"id": "https://openalex.org/W1", "is_retracted": False}]
    if params.get("include_pulled") == "true":
        works.append({"id": "https://openalex.org/W2", "is_retracted": True})
    if "group_by" in params:
        return {"meta": {"count": len(works)}, "group_by": [
            {"key": "2022", "key_display_name": "2022", "count": len(works)}]}
    return {"meta": {"count": len(works)}, "results": works}


@pytest.mark.parametrize("kwargs", [{}, {"sample": 2}])
@pytest.mark.parametrize("api_key", ["", "k"])
def test_retracted_works_are_downloaded(kwargs, api_key):
    session = FakeSession(_openalex_with_a_retracted_work)
    c = OpenAlexClient(cache_dir=None, session=session, api_key=api_key)
    df = fetch_works(years=2022, client=c, **kwargs)
    assert integrity_summary(df).loc["all", "retracted"] == 1


def test_retracted_works_are_counted():
    c = OpenAlexClient(cache_dir=None, api_key="",
                       session=FakeSession(_openalex_with_a_retracted_work))
    counts = count_works("publication_year", years=2022, client=c)
    assert counts.to_dict() == {"2022": 2} and counts.attrs["total"] == 2
    assert source_growth(["S1"], (2022, 2022), client=c)["works"].tolist() == [2]


def test_a_busy_search_is_not_a_spent_budget(monkeypatch):
    monkeypatch.setattr("metascience._http.time.sleep", lambda s: None)
    busy = FakeResponse({"message": "Anonymous search is temporarily rate-limited."}, 429)
    c = OpenAlexClient(cache_dir=None, session=FakeSession(lambda u, p: busy), api_key="")
    with pytest.raises(OpenAlexError, match="temporarily rate-limited"):
        fetch_works(years=2023, client=c)
