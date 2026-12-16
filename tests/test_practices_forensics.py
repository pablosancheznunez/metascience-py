import math

import pandas as pd
import pytest
from conftest import FakeSession

from metascience import (
    OpenAlexClient,
    ai_disclosure_rate,
    apc_summary,
    collaboration_summary,
    impact_summary,
    list_breakdown,
    topic_breakdown,
    works_to_frame,
)
from metascience import forensics as fx
from metascience.openalex import abstract_from_index


@pytest.fixture
def full(pages):
    return works_to_frame((w for p in pages for w in p["results"]), include_abstracts=True)


def test_new_columns(works):
    w = works.set_index("openalex_id")
    assert w.loc["W1", "fwci"] == 2.5 and bool(w.loc["W1", "top_10_percent"])
    assert w.loc["W1", "apc_paid_usd"] == 2200
    assert w.loc["W1", "study_designs"] == ["Randomized Controlled Trial"]
    assert w.loc["W1", "field"] == "Computer Science"
    assert w.loc["W1", "subfield"] == "Information Systems"
    assert w.loc["W1", "max_affiliations_per_author"] == 3
    assert w.loc["W1", "institution_ids"] == ["I1", "I2", "I3"]
    assert w.loc["W1", "countries"] == ["ES", "FR"]
    assert w.loc["W1", "source_id"] == "S1"
    assert bool(w.loc["W4", "source_suspected_hijacked"])
    assert pd.isna(w.loc["W3", "fwci"])


def test_abstract_rebuilt(full):
    assert full.set_index("openalex_id").loc["W1", "abstract"] == (
        "We use counterfeit consciousness here.")
    assert abstract_from_index(None) is None


# -- practices -----------------------------------------------------------------


def test_impact_summary(works):
    row = impact_summary(works).loc["all"]
    assert row["n"] == 4 and row["n_with_fwci"] == 3
    assert row["mean_fwci"] == pytest.approx((2.5 + 0.5 + 1.0) / 3)
    assert row["median_fwci"] == pytest.approx(1.0)
    assert row["top_10"] == pytest.approx(2 / 3)   # W1, W4 of 3 with percentile
    assert row["top_1"] == pytest.approx(1 / 3)
    assert row["top_10_ci_low"] < row["top_10"] < row["top_10_ci_high"]


def test_apc_summary(works):
    row = apc_summary(works).loc["all"]
    assert row["n_with_apc"] == 2
    assert row["estimated_total_usd"] == 2200
    assert row["share_with_apc"] == pytest.approx(0.5)


def test_collaboration_summary(works):
    out = collaboration_summary(works)
    row = out.loc["all"]
    assert row["international"] == pytest.approx(0.25)
    assert row["multi_institution"] == pytest.approx(0.25)
    assert row["single_author"] == pytest.approx(0.5)
    by_year = collaboration_summary(works, by="year")
    assert by_year.loc[2023, "international"] == pytest.approx(0.5)


def test_ai_disclosure_rate(works):
    row = ai_disclosure_rate(works).loc["all"]
    assert row["with_ai_disclosure"] == 1
    assert row["ai_disclosure_rate"] == pytest.approx(0.25)


def test_list_and_topic_breakdown(works):
    sdgs = list_breakdown(works, "sdgs", share=False)
    assert sdgs["Good health and well-being"] == 2
    assert list_breakdown(works, "sdgs")["Quality education"] == pytest.approx(0.25)
    fields = topic_breakdown(works, "field", share=False)
    assert fields["Computer Science"] == 2 and fields["unknown"] == 1
    with pytest.raises(ValueError):
        topic_breakdown(works, "planet")


# -- forensics -----------------------------------------------------------------


def test_tortured_phrases(full):
    found = fx.tortured_phrases(full)
    assert found["openalex_id"].tolist() == ["W1"]
    assert found["expected"].iloc[0] == "artificial intelligence"
    assert found["column"].iloc[0] == "abstract"
    custom = fx.tortured_phrases(full, {"Gold": "gold"})
    assert "W1" in custom["openalex_id"].tolist()


def test_load_phrases(tmp_path):
    f = tmp_path / "p.csv"
    f.write_text("# comment\nsignal to clamor,signal to noise\nodd phrase,\n", encoding="utf-8")
    phrases = fx.load_phrases(f)
    assert phrases == {"signal to clamor": "signal to noise", "odd phrase": ""}


def test_local_screens(works):
    assert fx.hijacked_sources(works)["openalex_id"].tolist() == ["W4"]
    assert fx.affiliation_inflation(works, 3)["openalex_id"].tolist() == ["W1"]
    assert fx.affiliation_inflation(works).empty            # default: 5+
    assert fx.affiliation_inflation(works, 3, max_authors=1).empty


def test_duplicate_titles():
    df = pd.DataFrame({
        "openalex_id": ["W1", "W2", "W3"], "doi": ["a", "b", "c"], "year": [2020, 2021, 2021],
        "source": ["J", "K", "J"],
        "title": ["A study of the thing in the place!", "a study of the THING in the place",
                  "Something else entirely and long enough"],
    })
    dup = fx.duplicate_titles(df)
    assert sorted(dup["openalex_id"]) == ["W1", "W2"]


def test_retraction_hotspots():
    df = pd.DataFrame({"source": ["A"] * 50 + ["B"] * 50,
                       "is_retracted": [True] * 20 + [False] * 30 + [False] * 50})
    out = fx.retraction_hotspots(df, by="source")
    assert bool(out.loc["A", "flag"]) and not bool(out.loc["B", "flag"])
    assert out.loc["A", "overall_rate"] == pytest.approx(0.2)


def test_forensic_screen(full):
    screen = fx.forensic_screen(full, min_affiliations=3).set_index("openalex_id")
    assert "retracted" in screen.loc["W2", "signals"]
    assert "suspected hijacked journal" in screen.loc["W4", "signals"]
    w1 = screen.loc["W1", "signals"]
    assert any("tortured phrases: counterfeit consciousness" in s for s in w1)
    assert any("affiliations" in s for s in w1)
    assert screen.loc["W1", "n_signals"] == 2
    assert "W3" not in screen.index


def _group_handler(responses):
    def handler(url, params):
        for key, answer in responses.items():
            if key in params["filter"]:
                return answer
        return {"meta": {"count": 0}, "group_by": []}
    return handler


def _groups(pairs, total=None):
    groups = [{"key": k, "key_display_name": n, "count": c} for k, n, c in pairs]
    return {"meta": {"count": total or sum(g["count"] for g in groups)}, "group_by": groups}


def test_hyperprolific_authors(works):
    handler = _group_handler({
        "authorships.author.id:A10,authors_count:<101": _groups(
            [("2023", "2023", 90), ("2022", "2022", 10)]),
    })
    c = OpenAlexClient(cache_dir=None, session=FakeSession(handler), api_key="")
    out = fx.hyperprolific_authors(works, client=c)
    assert out.to_dict("records") == [
        {"author_id": "A10", "year": 2023, "works": 90, "works_in_this_set": 1}]


def test_citation_concentration():
    works = pd.DataFrame({"openalex_id": ["W1", "W2"], "cited_by_count": [40, 30],
                          "source_id": ["S1", "S9"]})
    handler = _group_handler({
        "cites:W1": _groups([("https://openalex.org/S1", "Own journal", 30),
                             ("https://openalex.org/S2", "Other", 10)]),
        "cites:W2": _groups([("https://openalex.org/S3", "A", 10),
                             ("https://openalex.org/S4", "B", 10),
                             ("unknown", "unknown", 10)]),
    })
    c = OpenAlexClient(cache_dir=None, session=FakeSession(handler), api_key="")
    out = fx.citation_concentration(works, client=c).set_index("openalex_id")
    assert out.loc["W1", "top_share"] == pytest.approx(0.75)
    assert out.loc["W1", "own_source_share"] == pytest.approx(0.75)
    assert out.loc["W1", "top_source_name"] == "Own journal"
    assert bool(out.loc["W1", "flag"]) and not bool(out.loc["W2", "flag"])
    assert out.loc["W1", "hhi"] == pytest.approx(0.75**2 + 0.25**2)


def test_source_growth():
    handler = _group_handler({"primary_location.source.id:S1": _groups(
        [("2021", "2021", 50), ("2022", "2022", 400), ("2023", "2023", 420)])})
    c = OpenAlexClient(cache_dir=None, session=FakeSession(handler), api_key="")
    out = fx.source_growth(["S1"], (2020, 2023), client=c).set_index("year")
    assert out.loc[2020, "works"] == 0 and math.isnan(out.loc[2021, "growth"])
    assert bool(out.loc[2022, "flag"]) and not bool(out.loc[2023, "flag"])


def test_hyperprolific_without_consortium_filter(works):
    seen = []

    def handler(url, params):
        seen.append(params["filter"])
        return {"meta": {"count": 0}, "group_by": []}

    c = OpenAlexClient(cache_dir=None, session=FakeSession(handler), api_key="")
    fx.hyperprolific_authors(works, candidates=1, max_authors=None, client=c)
    assert "authors_count" not in seen[0]
