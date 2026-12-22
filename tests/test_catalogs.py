import pytest

import metascience as ms
from metascience import forensics as fx
from metascience.catalogs import CATALOGS


class _Fake:
    def __init__(self, body: bytes, status: int = 200):
        self.status, self.body, self.error = status, body, None

    @property
    def ok(self):
        return self.status == 200


@pytest.fixture(autouse=True)
def _data_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("METASCIENCE_DATA", str(tmp_path))
    yield tmp_path
    ms.reset_catalogs()  # the table in memory goes back to the shipped one


def test_tortured_phrases_come_from_the_shipped_catalog():
    assert fx.TORTURED_PHRASES["profound learning"] == "deep learning"
    info = ms.catalog_info()
    assert list(info["catalog"]) == list(CATALOGS)
    assert info.loc[0, "source"] == "shipped"
    assert info.loc[0, "rows"] == len(fx.TORTURED_PHRASES)


def test_update_and_reset(monkeypatch):
    body = b"phrase,expected\nprofound learning,deep learning\nhaphazard woodland,random forest\n"
    monkeypatch.setattr("metascience.catalogs._get", lambda url: _Fake(body))
    out = ms.update_catalogs()
    assert out.loc[0, "status"] == "updated"
    assert len(ms.read_catalog("tortured_phrases.csv")) == 2
    assert ms.catalog_info().loc[0, "source"] == "updated"
    assert "haphazard woodland" in fx.TORTURED_PHRASES  # in use at once
    assert len(fx.TORTURED_PHRASES) == 2
    ms.reset_catalogs()
    assert len(fx.TORTURED_PHRASES) > 2
    assert ms.catalog_info().loc[0, "source"] == "shipped"


def test_update_refuses_other_columns(monkeypatch):
    monkeypatch.setattr("metascience.catalogs._get", lambda url: _Fake(b"a,b,c\n1,2,3\n"))
    out = ms.update_catalogs("tortured_phrases.csv")
    assert out.loc[0, "status"].startswith("not updated: its columns differ")
