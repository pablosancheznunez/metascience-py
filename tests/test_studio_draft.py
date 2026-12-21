"""The Word draft of the paper: sentences, APA tables, figures and limitations."""

import io

import pytest

import metascience as ms
from metascience.studio.draft import figures, paper_draft, result_tables
from metascience.studio.explain import EXPLAIN, MEASURE, function_of, functions_by_name

docx = pytest.importorskip("docx")
pytest.importorskip("matplotlib")

CODE = [
    "works = ms.example_works()",
    'sources = ms.frequencies(works, "source", top=20)',
    'oa_rate = ms.oa_rate(works, by="year", ci=True)',
    'unit_impact = ms.unit_impact(works, by="country", min_works=3)',
    'cooccurrence = ms.cooccurrence(works, "keywords", top=60)',
]


@pytest.fixture(scope="module")
def results() -> dict:
    space: dict = {"ms": ms}
    exec("\n".join(CODE), space)
    return {k: space[k] for k in ("sources", "oa_rate", "unit_impact", "cooccurrence")}


def test_functions_are_found_in_the_code() -> None:
    assert function_of('x = ms.oa_rate(works, by="year")') == "oa_rate"
    made = functions_by_name(CODE)
    assert made["sources"] == "frequencies" and made["unit_impact"] == "unit_impact"
    assert set(MEASURE) <= set(EXPLAIN) | {"frequencies"}


def test_draft_reports_each_result(results) -> None:  # noqa: ANN001
    doc = docx.Document(
        io.BytesIO(paper_draft(results, CODE, n=500, title="Open access in paper mills"))
    )
    text = "\n".join(p.text for p in doc.paragraphs)
    assert "Open access in paper mills" in text
    assert "the open share went from" in text and "(see Table 2 and Figure 2)." in text
    assert "the highest by normalised citations (MNCS) were" in text
    assert "the network has" in text
    for heading in (
        "Introduction",
        "Results",
        "Limitations",
        "Data and code availability",
        "References",
    ):
        assert heading in text, heading
    assert len(doc.tables) == 4 and len(doc.inline_shapes) == 3


def test_draft_in_spanish(results) -> None:  # noqa: ANN001
    doc = docx.Document(io.BytesIO(paper_draft(results, CODE, n=500, lang="es")))
    text = "\n".join(p.text for p in doc.paragraphs)
    assert (
        "la proporción en abierto pasó de" in text and "(véase la Tabla 2 y la Figura 2)." in text
    )


def test_headings_are_unique_and_figures_named(results) -> None:  # noqa: ANN001
    headings = [h for _, h, _, _ in result_tables(results, CODE)]
    assert len(headings) == len(set(headings))
    names = figures(results, CODE)
    assert {n.rsplit(".", 1)[1] for n in names} == {"png", "svg"} and len(names) == 6
