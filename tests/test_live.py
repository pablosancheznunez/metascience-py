"""Checks against the real APIs. Run weekly by the api-canary workflow so that
changes in OpenAlex or Crossref are noticed without anyone watching."""

import pytest

import metascience as ms
from metascience import forensics as fx

pytestmark = pytest.mark.live


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    return ms.OpenAlexClient(cache_dir=tmp_path_factory.mktemp("cache"))


@pytest.fixture(scope="module")
def sample(client):
    return ms.fetch_works(years=2024, types="article", sample=60, seed=1,
                          include_abstracts=True, include_references=True, client=client)


def test_fields_still_exist(sample):
    assert len(sample) == 60
    for col in ("fwci", "citation_percentile", "topic", "field", "source_id", "author_ids"):
        assert sample[col].notna().any(), col
    assert sample["abstract"].notna().any()
    assert sample["referenced_works"].map(len).sum() > 0
    assert sample["oa_status"].isin([*ms.OA_STATUSES, "unknown"]).all()


def test_indicators_run(sample):
    assert ms.impact_summary(sample).loc["all", "n"] == 60
    assert ms.collaboration_summary(sample).loc["all", "n"] == 60
    ms.apc_summary(sample)
    ms.ai_disclosure_rate(sample)
    fx.forensic_screen(sample)


def test_group_by_counts(client):
    counts = ms.oa_counts(years=2024, types="article", client=client)
    assert counts.loc["all", "n"] > 1_000_000


def test_cites_group_by(client):
    out = fx.citation_concentration(
        ms.fetch_works(years=2015, types="article", max_works=1, client=client),
        min_citations=1, max_works=1, client=client)
    assert len(out) == 1 and 0 < out["top_share"].iloc[0] <= 1


def test_doi_lookup(client, sample):
    dois = sample["doi"].dropna().head(5).tolist()
    exported = ms.importers.pd.DataFrame({"doi": dois})
    for col in ms.importers.EXPORT_COLUMNS:
        if col not in exported:
            exported[col] = None
    assert ms.enrich(exported, client=client)["matched"].all()


def test_crossref_notices(tmp_path):
    notices = ms.update_notices(["10.1016/s0140-6736(97)11096-0"],
                                client=ms.CrossrefClient(cache_dir=tmp_path))
    assert "retraction" in set(notices["update_type"])
