import pandas as pd
import pytest
from conftest import FakeSession

from metascience import OpenAlexClient, OpenAlexError, fetch_works
from metascience.openalex import COLUMNS, build_filter, normalize_ror


def test_build_filter():
    assert build_filter({"publication_year": (2020, 2024)}) == "publication_year:2020-2024"
    assert build_filter({"type": ["article", "review"]}) == "type:article|review"
    assert build_filter({"is_oa": True, "x": None}) == "is_oa:true"


def test_normalize_ror():
    full = "https://ror.org/012345678"
    assert normalize_ror("012345678") == full
    assert normalize_ror("ror.org/012345678") == full
    assert normalize_ror(full + "/") == full


def test_fetch_works_pages_and_dedupes(client):
    df = fetch_works(ror="012345678", years=(2023, 2024), client=client)
    assert list(df.columns) == list(COLUMNS)
    assert df["openalex_id"].tolist() == ["W1", "W2", "W3", "W4"]
    calls = client.session.calls
    assert [c["params"]["cursor"] for c in calls] == ["*", "page2", "page3"]
    assert calls[0]["params"]["filter"] == (
        "authorships.institutions.ror:https://ror.org/012345678,publication_year:2023-2024"
    )
    assert "api_key" not in calls[0]["params"]


def test_flattened_values(works):
    w1 = works.set_index("openalex_id").loc["W1"]
    assert w1["doi"] == "10.1000/abc.1"
    assert w1["n_authors"] == 2 and w1["n_authors_orcid"] == 1
    assert bool(w1["has_funder"]) and w1["license"] == "cc-by"
    assert pd.isna(works.set_index("openalex_id").loc["W2", "source"])


def test_max_works(client):
    df = fetch_works(years=2023, max_works=2, client=client)
    assert len(df) == 2
    assert len(client.session.calls) == 1


def test_needs_some_filter(client):
    with pytest.raises(ValueError):
        fetch_works(client=client)


def test_api_key_sent_but_not_cached(pages, tmp_path):
    session = FakeSession(pages)
    c = OpenAlexClient(api_key="secret", cache_dir=tmp_path, session=session)
    fetch_works(years=2023, client=c)
    assert session.calls[0]["params"]["api_key"] == "secret"
    for f in tmp_path.iterdir():
        assert "secret" not in f.read_text(encoding="utf-8")


def test_cache_reused(pages, tmp_path):
    session = FakeSession(pages)
    c = OpenAlexClient(cache_dir=tmp_path, session=session, api_key="")
    first = fetch_works(years=2023, client=c)
    n_calls = len(session.calls)
    second = fetch_works(years=2023, client=c)
    assert len(session.calls) == n_calls
    assert first.equals(second)


def test_retries_then_succeeds(pages, monkeypatch):
    monkeypatch.setattr("metascience.openalex.time.sleep", lambda s: None)
    session = FakeSession(pages, fail_first=2)
    c = OpenAlexClient(cache_dir=None, session=session, api_key="")
    assert len(fetch_works(years=2023, client=c)) == 4


def test_client_error_not_retried(pages, monkeypatch):
    monkeypatch.setattr("metascience.openalex.time.sleep", lambda s: None)
    session = FakeSession(pages, fail_first=10, status=400)
    c = OpenAlexClient(cache_dir=None, session=session, api_key="")
    with pytest.raises(OpenAlexError):
        fetch_works(years=2023, client=c)
    assert len(session.calls) == 1


@pytest.mark.live
def test_live_openalex(tmp_path):
    df = fetch_works(years=2024, types="article", max_works=5,
                     client=OpenAlexClient(cache_dir=tmp_path))
    assert len(df) == 5
    assert df["oa_status"].notna().all()
