import json

import numpy as np
import pandas as pd
import pytest
from conftest import FakeResponse, FakeSession

from metascience import (
    UnpaywallClient,
    oa_agreement,
    proportion_table,
    provenance,
    save,
    unpaywall_status,
    wilson_ci,
)
from metascience._http import normalize_doi
from metascience.cli import main, parse_years

# -- stats -------------------------------------------------------------------


def test_wilson_known_value():
    low, high = wilson_ci(8, 10)
    assert low == pytest.approx(0.4902, abs=1e-4)
    assert high == pytest.approx(0.9433, abs=1e-4)


def test_wilson_edges():
    low, high = wilson_ci(0, 50)
    assert low == 0 and 0 < high < 0.1
    low, high = wilson_ci(0, 0)
    assert np.isnan(low) and np.isnan(high)
    with pytest.raises(ValueError):
        wilson_ci(1, 2, level=1.5)


def test_wilson_vectorised():
    low, high = wilson_ci(pd.Series([1, 5], index=["a", "b"]), pd.Series([10, 10],
                                                                       index=["a", "b"]))
    assert list(low.index) == ["a", "b"] and (low < high).all()


def test_proportion_table():
    t = proportion_table(pd.Series([3, 0]), pd.Series([4, 0]))
    assert t["rate"].iloc[0] == 0.75 and np.isnan(t["rate"].iloc[1])


# -- helpers & provenance ------------------------------------------------------


def test_normalize_doi():
    assert normalize_doi("https://doi.org/10.1/ABC") == "10.1/abc"
    assert normalize_doi("doi:10.1/x ") == "10.1/x"
    assert normalize_doi(None) is None and normalize_doi(float("nan")) is None


def test_save_writes_provenance(tmp_path, works):
    works.attrs["provenance"] = {"source": "OpenAlex", "query": {"filter": "x"}}
    meta = save(works, tmp_path / "works.csv", index=False)
    assert (tmp_path / "works.csv").exists()
    assert json.loads(meta.read_text(encoding="utf-8"))["source"] == "OpenAlex"


# -- Unpaywall ---------------------------------------------------------------


def unpaywall_handler(url, params):
    assert params["email"] == "me@example.org"
    if url.endswith("10.1000/abc.1"):
        return {"is_oa": True, "oa_status": "gold",
                "best_oa_location": {"license": "cc-by", "host_type": "publisher",
                                     "version": "publishedVersion"}}
    if url.endswith("10.1000/abc.3"):
        return {"is_oa": True, "oa_status": "bronze", "best_oa_location": None}
    return FakeResponse({"error": "not found"}, status_code=404)


def test_unpaywall_status_and_agreement(works, tmp_path):
    c = UnpaywallClient(email="me@example.org", cache_dir=tmp_path,
                        session=FakeSession(unpaywall_handler))
    up = unpaywall_status(works["doi"], client=c)
    assert up["found"].tolist() == [True, True, False]
    assert up.set_index("doi").loc["10.1000/abc.1", "license"] == "cc-by"
    assert provenance(up)["source"] == "Unpaywall"
    for f in tmp_path.iterdir():
        assert "me@example.org" not in f.read_text(encoding="utf-8")
    table, agreement = oa_agreement(works, up)
    assert agreement == pytest.approx(0.5)        # abc.1 agrees, abc.3 differs
    assert table.loc["green", "bronze"] == 1


def test_unpaywall_needs_email(monkeypatch):
    monkeypatch.delenv("UNPAYWALL_EMAIL", raising=False)
    with pytest.raises(ValueError):
        UnpaywallClient(cache_dir=None)


# -- CLI ---------------------------------------------------------------------


def test_parse_years():
    assert parse_years("2024") == 2024
    assert parse_years("2020-2024") == (2020, 2024)
    assert parse_years(None) is None


def test_cli_requires_scope(capsys):
    assert main(["oa"]) == 2
    assert "at least one" in capsys.readouterr().err


def test_cli_oa_counts(monkeypatch, capsys, tmp_path):
    from test_indicators import counts_handler

    import metascience.cli as cli

    real = cli.OpenAlexClient

    def fake_client(**kwargs):
        return real(api_key="", cache_dir=None, session=FakeSession(counts_handler))

    monkeypatch.setattr(cli, "OpenAlexClient", fake_client)
    assert main(["oa", "--ror", "012345678", "--years", "2023-2024", "--by-year"]) == 0
    out = capsys.readouterr().out
    assert "2023" in out and "2024" in out

    target = tmp_path / "oa.csv"
    assert main(["benchmark", "--ror", "012345678", "--country", "es", "--years", "2024",
                 "-o", str(target)]) == 0
    table = pd.read_csv(target, index_col=0)
    assert list(table.index) == ["target", "ES"]
    assert (tmp_path / "oa.provenance.json").exists()
