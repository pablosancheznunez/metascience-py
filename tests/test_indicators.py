import math

import pandas as pd
import pytest

from metascience import (
    OA_STATUSES,
    integrity_summary,
    license_breakdown,
    oa_breakdown,
    oa_rate,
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
