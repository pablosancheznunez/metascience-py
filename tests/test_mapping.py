import pandas as pd
import pytest

import metascience as ms
from metascience import mapping


def _works():
    # two themes (deep learning / retractions) and a citation chain
    rows = [
        (
            "W1",
            2015,
            "J. Neural",
            ["A1", "A2"],
            ["ES", "FR"],
            ["deep learning", "neural network", "images"],
            [],
        ),
        (
            "W2",
            2016,
            "J. Neural",
            ["A1", "A3"],
            ["ES"],
            ["deep learning", "neural network", "speech"],
            ["W1"],
        ),
        (
            "W3",
            2017,
            "J. Neural",
            ["A2"],
            ["FR", "DE"],
            ["deep learning", "images", "speech"],
            ["W1", "W2"],
        ),
        (
            "W4",
            2018,
            "Integrity",
            ["A4", "A5"],
            ["US"],
            ["retractions", "misconduct", "peer review"],
            ["W9"],
        ),
        (
            "W5",
            2019,
            "Integrity",
            ["A4"],
            ["US", "GB"],
            ["retractions", "misconduct", "paper mills"],
            ["W4", "W9"],
        ),
        (
            "W6",
            2021,
            "Integrity",
            ["A5", "A1"],
            ["GB", "ES"],
            ["retractions", "paper mills", "peer review"],
            ["W4", "W5", "W1"],
        ),
        ("W7", 2022, "Other", ["A1"], ["ES"], ["deep learning", "paper mills"], ["W1", "W6"]),
    ]
    return pd.DataFrame(
        rows,
        columns=[
            "openalex_id",
            "year",
            "source",
            "author_ids",
            "countries",
            "keywords",
            "referenced_works",
        ],
    ).assign(title=lambda d: "T" + d["openalex_id"])


def test_frequencies_and_cooccurrence():
    w = _works()
    f = ms.frequencies(w, "keywords")
    assert f.iloc[0]["item"] == "deep learning" and f.iloc[0]["n"] == 4
    e = ms.cooccurrence(w, "keywords")
    top = e.iloc[0]
    assert {top["source"], top["target"]} in (
        {"deep learning", "neural network"},
        {"deep learning", "images"},
        {"deep learning", "speech"},
        {"retractions", "misconduct"},
        {"paper mills", "retractions"},
        {"peer review", "retractions"},
    )
    assert (e["source"] < e["target"]).all()
    assoc = ms.cooccurrence(w, "keywords", normalise="association")
    assert (assoc["weight"] > 0).all()
    with pytest.raises(ValueError):
        ms.cooccurrence(w, "keywords", normalise="nope")


def test_collaboration_fractional():
    e = ms.collaboration(_works(), "countries")
    es_fr = e[(e["source"] == "ES") & (e["target"] == "FR")]["weight"].iloc[0]
    assert es_fr == 1.0
    with pytest.raises(ValueError):
        ms.collaboration(_works(), "planets")


def test_cocitation_coupling_and_local_citations():
    w = _works()
    cc = ms.cocitation(w, min_weight=1)
    assert ((cc["source"] == "W1") & (cc["target"] == "W2")).any()
    cp = ms.coupling(w, normalise=None)
    pair = cp[(cp["source"] == "W4") & (cp["target"] == "W5")]
    assert pair["weight"].iloc[0] == 1  # both cite W9
    cosine = ms.coupling(w)
    assert cosine[(cosine["source"] == "W4") & (cosine["target"] == "W5")]["weight"].iloc[
        0
    ] == pytest.approx(1 / 2**0.5)
    lc = ms.local_citations(w)
    assert lc.iloc[0]["openalex_id"] == "W1" and lc.iloc[0]["local_citations"] == 4
    h = ms.historiograph(w, top=5)
    assert set(h.columns) >= {"source", "target", "source_year", "target_year"}
    assert ((h["source"] == "W2") & (h["target"] == "W1")).any()


def test_bradford_and_lotka():
    b = ms.bradford(_works())
    assert b.iloc[0]["zone"] == 1 and b["zone"].max() <= 3
    lk = ms.lotka(_works())
    assert lk["n_authors"].sum() == 5
    assert "beta" in lk.attrs


def test_thematic_map_and_evolution():
    w = _works()
    themes = ms.thematic_map(w, min_count=1, min_cluster=2)
    assert len(themes) >= 2
    assert set(themes["quadrant"]) <= {"motor", "niche", "emerging or declining", "basic"}
    assert "members" in themes.attrs
    maps, flows = ms.thematic_evolution(w, [2018], min_count=1, min_cluster=2)
    assert list(maps) == ["2015-2018", "2019-2022"]
    assert set(flows.columns) >= {"from_theme", "to_theme", "inclusion"}


def test_three_fields_and_export(tmp_path):
    w = _works()
    t = ms.three_fields(w, ("author_ids", "keywords", "source"), top=5)
    assert set(t["from_field"]) == {"author_ids", "keywords"}
    e = ms.cooccurrence(w, "keywords")
    vos = ms.export_network(e, tmp_path / "kw")
    assert all(p.exists() for p in vos)
    net = ms.export_network(e, tmp_path / "kw", format="pajek")[0]
    assert net.read_text(encoding="utf-8").startswith("*Vertices")
    gephi = ms.export_network(e, tmp_path / "kw", format="gephi")
    assert pd.read_csv(gephi[1]).columns.tolist() == ["Source", "Target", "Weight", "Type"]


def test_items_accepts_text_lists():
    assert mapping._items("a; b;a ; ") == ["a", "b"]
    assert mapping._items(None) == []
