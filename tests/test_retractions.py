import pandas as pd
import pytest
from conftest import FakeSession, works_handler

from metascience import (
    CrossrefClient,
    OpenAlexClient,
    citations_after_retraction,
    cited_retracted,
    fetch_works,
    provenance,
    retraction_dates,
    retraction_summary,
    update_notices,
)

RETRACTED = [
    {"id": "https://openalex.org/W101", "doi": "https://doi.org/10.1000/RET.101",
     "title": "Retracted 101", "publication_year": 2020},
    {"id": "https://openalex.org/W102", "doi": "https://doi.org/10.1000/ret.102",
     "title": "Retracted 102", "publication_year": 2021},
]

NOTICES = {
    "10.1000/ret.101": [
        {"type": "retraction", "label": "Retraction", "source": "retraction-watch",
         "updated": {"date-parts": [[2022, 5, 1]]}, "record-id": "1"},
        {"type": "correction", "label": "Correction", "source": "publisher",
         "updated": {"date-parts": [[2021, 1]]}},
    ],
    "10.1000/ret.102": [
        {"type": "retraction", "label": "Retraction", "source": "retraction-watch",
         "updated": {"date-parts": [[2023, 3, 1]]}, "record-id": "2"},
    ],
}


def openalex_handler(pages):
    base = works_handler(pages)

    def handler(url, params):
        if params["filter"].startswith("openalex:"):
            ids = params["filter"].split(",")[0].removeprefix("openalex:").split("|")
            results = [w for w in RETRACTED if w["id"].rsplit("/", 1)[-1] in ids]
            return {"meta": {"count": len(results), "next_cursor": None}, "results": results}
        return base(url, params)

    return handler


def crossref_handler(url, params):
    assert url.endswith("/works")
    wanted = [f.removeprefix("updates:") for f in params["filter"].split(",")]
    items = []
    for i, doi in enumerate(wanted):
        for j, notice in enumerate(NOTICES.get(doi, [])):
            items.append({"DOI": f"10.9999/notice.{i}.{j}", "title": [f"Notice {doi}"],
                          "update-to": [{"DOI": doi.upper(), **notice},
                                        {"DOI": "10.1/unrelated", "type": "retraction"}]})
    return {"message": {"items": items, "next-cursor": None}}


@pytest.fixture
def oa_client(pages):
    return OpenAlexClient(cache_dir=None, session=FakeSession(openalex_handler(pages)),
                          api_key="")


@pytest.fixture
def cr_client():
    return CrossrefClient(cache_dir=None, session=FakeSession(crossref_handler), mailto="")


@pytest.fixture
def cited(oa_client):
    works = fetch_works(years=(2023, 2024), include_references=True, client=oa_client)
    return cited_retracted(works, client=oa_client)


def test_cited_retracted(cited, oa_client):
    pairs = sorted(zip(cited["citing_id"], cited["retracted_id"], strict=True))
    assert pairs == [("W1", "W101"), ("W2", "W101"), ("W2", "W102")]
    assert set(cited["retracted_doi"]) == {"10.1000/ret.101", "10.1000/ret.102"}
    lookup = [c for c in oa_client.session.calls if c["params"]["filter"].startswith("openalex:")]
    assert len(lookup) == 1
    assert lookup[0]["params"]["filter"].endswith("is_retracted:true")
    assert provenance(cited)["query"]["references_checked"] == 3


def test_cited_retracted_needs_references(works):
    with pytest.raises(KeyError, match="include_references"):
        cited_retracted(works)


def test_update_notices(cr_client):
    notices = update_notices(["https://doi.org/10.1000/ret.101", "10.1000/none"],
                             client=cr_client)
    assert notices["update_type"].tolist() == ["correction", "retraction"]
    assert notices["doi"].eq("10.1000/ret.101").all()
    assert notices["update_date"].iloc[1] == pd.Timestamp("2022-05-01")
    assert "mailto" not in cr_client.session.calls[0]["params"]


def test_crossref_mailto_sent(monkeypatch):
    monkeypatch.setenv("CROSSREF_MAILTO", "someone@example.org")
    c = CrossrefClient(cache_dir=None, session=FakeSession(crossref_handler))
    update_notices(["10.1000/ret.101"], client=c)
    assert c.session.calls[0]["params"]["mailto"] == "someone@example.org"


def test_retraction_dates(cr_client):
    dates = retraction_dates(update_notices(["10.1000/ret.101", "10.1000/ret.102"],
                                            client=cr_client))
    assert dates["10.1000/ret.101"] == pd.Timestamp("2022-05-01")


def test_citations_after_retraction(cited, cr_client):
    out = citations_after_retraction(cited, client=cr_client)
    flags = {(r.citing_id, r.retracted_id): r.cited_after_retraction for r in out.itertuples()}
    assert bool(flags[("W1", "W101")])  # cited 2023, retracted 2022
    assert pd.isna(flags[("W2", "W102")])        # same year: unknown
    summary = retraction_summary(out).set_index("citing_id")
    assert summary.loc["W2", "retracted_references"] == 2
    assert summary.loc["W2", "cited_after_retraction"] == 1


def test_cited_retracted_batch_limit(oa_client):
    works = fetch_works(years=2023, include_references=True, client=oa_client)
    with pytest.raises(ValueError):
        cited_retracted(works, batch_size=101, client=oa_client)
