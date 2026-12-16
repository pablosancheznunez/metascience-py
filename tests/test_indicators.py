import math

import pandas as pd
import pytest
from conftest import FakeSession

from metascience import (
    OA_STATUSES,
    OpenAlexClient,
    benchmark_oa,
    integrity_summary,
    license_breakdown,
    oa_breakdown,
    oa_counts,
    oa_rate,
    provenance,
    quality_report,
    retracted,
    works_to_frame,
)


def test_oa_breakdown_overall(works):
    out = oa_breakdown(works, share=False)
    assert list(out.columns) == [*OA_STATUSES, "n"]
    row = out.loc["all"]
    assert row["gold"] == 1 and row["closed"] == 1 and row["diamond"] == 1
    assert row["n"] == 4


def test_oa_breakdown_by_year_share(works):
    out = oa_breakdown(works, by="year")
    assert out.loc[2023, "gold"] == pytest.approx(0.5)
    assert out.loc[2024, "green"] == pytest.approx(0.5)
    assert out[list(OA_STATUSES)].sum(axis=1).round(6).eq(1).all()


def test_oa_rate(works):
    assert oa_rate(works) == pytest.approx(0.75)
    by_year = oa_rate(works, by="year")
    assert by_year.loc[2023] == pytest.approx(0.5)
    assert by_year.loc[2024] == pytest.approx(1.0)


def test_oa_rate_with_ci(works):
    out = oa_rate(works, ci=True)
    row = out.loc["all"]
    assert row["k"] == 3 and row["n"] == 4
    assert row["oa_rate"] == pytest.approx(0.75)
    assert row["ci_low"] < 0.75 < row["ci_high"]
    by_year = oa_rate(works, by="year", ci=True)
    assert by_year.loc[2024, "ci_high"] == pytest.approx(1.0)


def test_license_breakdown(works):
    out = license_breakdown(works, share=False)
    assert out["no license"] == 2 and out["cc-by"] == 1


def test_retracted(works):
    r = retracted(works)
    assert r["openalex_id"].tolist() == ["W2"]


def test_integrity_summary(works):
    out = integrity_summary(works)
    row = out.loc["all"]
    assert row["n"] == 4 and row["retracted"] == 1
    assert row["retraction_rate"] == pytest.approx(0.25)
    assert row["retraction_ci_low"] < 0.25 < row["retraction_ci_high"]
    assert row["orcid_coverage"] == pytest.approx(2 / 4)
    assert row["funder_declared"] == pytest.approx(0.5)


def test_integrity_summary_no_authors_is_nan(works):
    out = integrity_summary(works, by="openalex_id")
    assert math.isnan(out.loc["W4", "orcid_coverage"])


def test_empty_frame():
    empty = works_to_frame([])
    assert oa_breakdown(empty).empty
    assert math.isnan(oa_rate(empty))
    assert retracted(empty).empty


def test_missing_column():
    with pytest.raises(KeyError):
        oa_breakdown(pd.DataFrame({"x": [1]}))


def test_derived_tables_keep_provenance(works):
    works.attrs["provenance"] = {"source": "OpenAlex", "query": {"filter": "x"}}
    out = oa_breakdown(works, by="year")
    assert provenance(out)["source"] == "OpenAlex"
    assert provenance(out)["derived_by"] == ["oa_breakdown(by='year', share=True)"]


def test_quality_report(works):
    works.attrs["provenance"] = {"total_results": 8}
    report = quality_report(works)
    assert report.loc["missing_doi", "n"] == 1
    assert report.loc["no_authors", "n"] == 1
    assert report.loc["not_downloaded", "n"] == 4
    assert bool(report.loc["missing_doi", "flag"])
    with pytest.warns(UserWarning):
        quality_report(works, warn=True)


# -- counts straight from OpenAlex ------------------------------------------

GROUPS = {
    2023: {"gold": 30, "closed": 50, "green": 20},
    2024: {"diamond": 10, "gold": 40, "closed": 50},
}


def counts_handler(url, params):
    flt = params["filter"]
    year = 2024 if "publication_year:2024" in flt else 2023
    scale = 10 if "country_code" in flt else 1
    groups = [{"key": k, "key_display_name": k, "count": v * scale}
              for k, v in GROUPS[year].items()]
    return {"meta": {"count": sum(g["count"] for g in groups)}, "group_by": groups}


def counts_client():
    return OpenAlexClient(cache_dir=None, session=FakeSession(counts_handler), api_key="")


def test_oa_counts_single_request():
    c = counts_client()
    out = oa_counts(ror="012345678", years=2024, client=c)
    assert len(c.session.calls) == 1
    assert c.session.calls[0]["params"]["group_by"] == "open_access.oa_status"
    assert out.loc["all", "gold"] == 40 and out.loc["all", "n"] == 100
    assert provenance(out)["source"] == "OpenAlex (group_by)"


def test_oa_counts_by_year_share():
    c = counts_client()
    out = oa_counts(ror="012345678", years=(2023, 2024), by_year=True, share=True, client=c)
    assert len(c.session.calls) == 2
    assert out.loc[2023, "green"] == pytest.approx(0.2)
    assert out.loc[2024, "diamond"] == pytest.approx(0.1)
    assert out.loc[2024, "n"] == 100


def test_oa_counts_by_year_needs_years():
    with pytest.raises(ValueError):
        oa_counts(ror="012345678", by_year=True, client=counts_client())


def test_benchmark_oa():
    out = benchmark_oa(
        {"target": {"ror": "012345678"},
         "ES": {"filters": {"authorships.institutions.country_code": "ES"}}},
        years=2024, client=counts_client(),
    )
    assert list(out.index) == ["target", "ES"]
    assert out.loc["target", "oa_rate"] == pytest.approx(0.5)
    assert out.loc["ES", "n"] == 1000
    # Larger reference group -> narrower interval
    width = out["ci_high"] - out["ci_low"]
    assert width["ES"] < width["target"]


def test_benchmark_oa_by_year():
    out = benchmark_oa({"target": {"ror": "012345678"}, "world": {}}, years=(2023, 2024),
                       by_year=True, client=counts_client())
    assert out.loc[("target", 2023), "oa_rate"] == pytest.approx(0.5)
    assert out.index.names == ["group", "year"]


def test_benchmark_unbounded_group_rejected():
    with pytest.raises(ValueError):
        benchmark_oa({"world": {}}, client=counts_client())
