"""Indicators, AI in science, transparency, forensics and validation."""

from types import SimpleNamespace

import pandas as pd
import pytest

import metascience as ms

TEMPLATE = (
    "we propose a novel hybrid framework for the classification of medical images based on "
    "an optimised network trained on a public dataset and evaluated with standard metrics"
)


def corpus() -> pd.DataFrame:
    rows = [
        # id, year, source, authors, refs, abstract, retracted, cited, countries
        ("W1", 2018, "S1", ["A1", "A2"], [], None, False, 10, ["ES"]),
        ("W2", 2019, "S1", ["A3"], [], "counterfeit consciousness here", False, 0, ["ES"]),
        ("W3", 2019, "S1", ["A4"], [], None, True, 5, ["ES"]),
        ("W4", 2021, "S1", ["A5"], ["W3", "W1"], None, False, 1, ["ES"]),
        ("W5", 2021, "S1", ["A1"], ["W1", "W6"], None, False, 2, ["ES"]),
        ("W6", 2020, "S1", ["A1", "A3"], [], None, False, 4, ["ES", "FR"]),
        ("W7", 2022, "S2", ["A2"], [], TEMPLATE, False, 0, ["ES"]),
        ("W8", 2022, "S3", ["A4"], [], TEMPLATE.replace("public", "private"), False, 0, ["ES"]),
    ]
    w = pd.DataFrame(
        rows,
        columns=[
            "openalex_id",
            "year",
            "source_id",
            "author_ids",
            "referenced_works",
            "abstract",
            "is_retracted",
            "cited_by_count",
            "countries",
        ],
    )
    w["author_names"] = w["author_ids"].map(lambda a: [f"Name {x}" for x in a])
    w["institution_ids"] = w["author_ids"].map(lambda a: [f"I{x}" for x in a])
    w["source"] = "Journal " + w["source_id"]
    w["doi"] = "10.1000/" + w["openalex_id"].str.lower()
    w["field"], w["type"], w["fwci"] = "Medicine", "article", 1.0
    w["title"] = "Work " + w["openalex_id"]
    return w


def test_indicators() -> None:
    c = corpus()
    p = ms.production(c).set_index("id")
    assert p.loc["A1", "works"] == 3 and p.loc["A1", "fractional"] == 2.0
    assert p.loc["A1", "name"] == "Name A1"
    assert ms.production(c, by="country").set_index("id").loc["FR", "fractional"] == 0.5
    assert ms.production(c, by="source").set_index("id").loc["S1", "works"] == 6
    assert ms.h_index([10, 8, 5, 4, 3]) == 4 and ms.h_index([]) == 0
    n = ms.normalised_citations(c, by=("field",)).set_index("openalex_id")
    assert n.loc["W1", "ncs"] == round(10 / 2.75, 3)
    imp = ms.unit_impact(c, by="author").set_index("id")
    assert imp.loc["A1", "citations"] == 16 and imp.loc["A1", "h_index"] == 2


def test_transparency() -> None:
    texts = pd.DataFrame(
        {
            "unit_id": ["a", "b", "c", "d", "e"],
            "text": [
                "Data availability: the data are deposited in Zenodo (10.5281/zenodo.123). "
                "Code is available at https://github.com/x/y.",
                "The datasets are available from the corresponding author upon reasonable request.",
                "RNA-seq data are available under accession GSE123456.",
                "Nothing about sharing here. Registered as NCT01234567 and CRD42020123456.",
                "Los datos están disponibles previa solicitud a los autores.",
            ],
        }
    )
    av = ms.availability(texts).set_index("unit_id")
    assert av.loc["a", "data"] == "open" and av.loc["a", "code"] == "open"
    assert av.loc["b", "data"] == "on_request" and av.loc["c", "data"] == "open"
    assert (
        av.loc["d", "data"] == "none" and av.loc["d", "registered"] == "clinicaltrials_gov prospero"
    )
    assert av.loc["e", "data"] == "on_request"
    assert set(ms.registrations(texts)["id"]) == {"NCT01234567", "CRD42020123456"}


def test_ai_in_science() -> None:
    w = pd.DataFrame(
        {
            "openalex_id": ["a", "b", "c"],
            "title": ["Deep learning for X", "ChatGPT in education", "Soil"],
            "abstract": [None, "We study large language models.", "Plain."],
        }
    )
    ai = ms.ai_methods(w).set_index("openalex_id")
    assert ai.loc["a", "deep_learning"] and ai.loc["b", "llm"] and not ai.loc["c", "any_ai"]
    rows = []
    for year in range(2018, 2025):
        for i in range(100):
            delve = year >= 2023 and i < 20 + (year - 2023) * 10
            rows.append(
                {
                    "openalex_id": f"{year}-{i}",
                    "year": year,
                    "abstract": "we delve into this" if delve else "plain text",
                }
            )
    v = ms.llm_vocabulary(pd.DataFrame(rows), markers=["delve"])
    mx = v[v["word"] == "(max)"].set_index("year")["lower_bound"]
    assert mx.loc[2023] == pytest.approx(0.2) and mx.loc[2024] == pytest.approx(0.3)


def test_forensic_patterns() -> None:
    c = corpus()
    sc = ms.self_citation(c).set_index("openalex_id")
    assert sc.loc["W5", "self_rate"] == 1.0 and sc.loc["W4", "self_rate"] == 0.0
    sa = ms.self_citation(c, by="author").set_index("author_id")
    assert sa.loc["A1", "self_citations"] == 2
    reuse = ms.text_reuse(c, threshold=0.5)
    assert reuse[["work_a", "work_b"]].values.tolist() == [["W7", "W8"]]
    screen = pd.DataFrame({"openalex_id": ["W3", "W4"], "n_signals": [1, 1]})
    net = ms.integrity_network(screen, c, text_pairs=reuse)
    edges = set(zip(net["source"], net["target"], net["kind"], strict=True))
    assert ("W3", "W4", "citation") in edges and ("W7", "W8", "text_reuse") in edges
    assert ("W4", "W8", "shared_author") not in edges


def test_reciprocity_and_spikes() -> None:
    rows = []
    for i in range(30):
        rows += [(f"J1-{i}", 2021, "J1", [f"X{i}"], []), (f"J2-{i}", 2021, "J2", [f"Y{i}"], [])]
    for i in range(30):
        rows += [
            (f"C2-{i}", 2022, "J2", [f"Z{i}"], [f"J1-{i}"]),
            (f"C1-{i}", 2022, "J1", [f"V{i}"], [f"J2-{i}"]),
        ]
    for i in range(60):
        rows.append((f"B{i}", 2022, f"K{i % 6}", [f"B{i}"], [f"B{(i + 7) % 60}"]))
    w = pd.DataFrame(
        rows, columns=["openalex_id", "year", "source_id", "author_ids", "referenced_works"]
    )
    rec = ms.journal_reciprocity(w, min_citations=10, min_ratio=2)
    assert rec[["source_a", "source_b"]].values.tolist() == [["J1", "J2"]]
    counts = {2018: 10, 2019: 12, 2020: 11, 2021: 40}
    g = pd.DataFrame(
        [(f"G{y}-{i}", y, "S", [f"G{y}-{i}"]) for y, n in counts.items() for i in range(n)],
        columns=["openalex_id", "year", "source_id", "author_ids"],
    )
    spikes = ms.productivity_spikes(g, factor=3, min_works=20)
    assert spikes[["id", "year", "previous_median", "ratio"]].values.tolist() == [
        ["S", 2021, 11.0, 3.64]
    ]


def test_retractions_and_validation(tmp_path) -> None:
    f = tmp_path / "rw.csv"
    pd.DataFrame(
        {
            "Record ID": [1, 2],
            "OriginalPaperDOI": ["10.1000/W3", "unavailable"],
            "RetractionNature": ["Retraction", "Correction"],
            "Reason": ["+Paper Mill;", "+Error;"],
            "RetractionDate": ["5/2/2023 0:00", "1/1/2020 0:00"],
        }
    ).to_csv(f, index=False)
    rw = ms.read_retraction_watch(f)
    assert rw.loc[0, "doi"] == "10.1000/w3" and pd.isna(rw.loc[1, "doi"])
    assert rw.loc[0, "retraction_date"] == "2023-05-02"
    c = corpus()
    m = ms.match_retractions(c, rw).set_index("openalex_id")
    assert m.loc["W3", "retracted"] and m.loc["W3", "rw_reasons"] == "+Paper Mill;"
    assert not m.loc["W1", "retracted"]
    truth = pd.Series({"a": True, "b": True, "c": False, "d": False, "e": False})
    ev = ms.evaluate_detector(["a", "c"], truth).set_index("measure")
    assert ev.loc["precision", "value"] == 0.5 and ev.loc["recall", "value"] == 0.5
    assert ev.loc["specificity", "value"] == round(2 / 3, 3)
    assert ev.attrs["confusion"] == {"tp": 1, "fp": 1, "fn": 1, "tn": 2}
    bench = ms.retraction_benchmark(c, ratio=2, by=("source_id",))
    assert bench["label"].sum() == 1 and (~bench["label"]).sum() == 2
    assert set(bench.loc[~bench["label"], "matched_to"]) == {"W3"}


def test_fetch_citing_works(monkeypatch) -> None:
    calls = []

    def fake(**kw):
        calls.append(kw["filters"]["cites"])
        return pd.DataFrame({"openalex_id": [f"C-{kw['filters']['cites']}", "SHARED"]})

    monkeypatch.setattr(ms.openalex, "fetch_works", fake)
    out = ms.fetch_citing_works(
        ["https://openalex.org/W1", "W2", "W1"], client=SimpleNamespace(last_retrieved=None)
    )
    assert calls == ["W1", "W2"] and sorted(out["openalex_id"]) == ["C-W1", "C-W2", "SHARED"]
