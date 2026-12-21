from pathlib import Path

import pytest

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest  # noqa: E402

APP = str(Path(__file__).parents[1] / "src" / "metascience" / "app.py")


def start() -> AppTest:
    return AppTest.from_file(APP, default_timeout=180).run()


def test_opens_on_import() -> None:
    at = start()
    assert not at.exception
    assert at.header[0].value == "Import data"


def test_example_through_every_step() -> None:
    at = start()
    at.button[0].click().run()  # load the example
    assert not at.exception, at.exception
    assert "500" in at.sidebar.success[0].value
    for step in (1, 2, 3):
        at.sidebar.radio[0].set_value(at.sidebar.radio[0].options[step]).run()
        assert not at.exception, (step, at.exception)
    code = at.code[0].value
    assert "works = ms.example_works()" in code
    assert "ms.thematic_map(works" in code and "ms.bradford(works)" in code
    labels = [b.label for b in at.get("download_button")]
    assert {"Excel", "CSV", "BibTeX"} <= set(labels)


def test_spanish() -> None:
    at = start()
    at.sidebar.selectbox[0].set_value("Español").run()
    assert at.header[0].value == "Importar datos"


def test_openalex_needs_a_query() -> None:
    at = start()
    at.radio[0].set_value(at.radio[0].options[1]).run()
    at.button[0].click().run()
    assert at.error and "search" in at.error[0].value


def test_ready_question_and_methods() -> None:
    at = start()
    at.button[0].click().run()
    at.sidebar.radio[0].set_value(at.sidebar.radio[0].options[2]).run()
    at.selectbox(key="recipe").set_value("Paper mill signals").run()
    at.button[0].click().run()  # "Answer"
    assert not at.exception, at.exception
    assert any("Done" in s.value for s in at.success)
    assert "recipe_pack" in [b.key for b in at.get("download_button")]
    at.sidebar.radio[0].set_value(at.sidebar.radio[0].options[3]).run()
    assert not at.exception, at.exception
    assert "ms.forensic_screen(works)" in at.code[0].value
    assert any("##### Methods" in m.value for m in at.markdown)


def test_paper_draft() -> None:
    at = start()
    at.button[0].click().run()
    at.sidebar.radio[0].set_value(at.sidebar.radio[0].options[2]).run()
    at.selectbox(key="recipe").set_value("Paper mill signals").run()
    at.button[0].click().run()
    at.sidebar.radio[0].set_value(at.sidebar.radio[0].options[3]).run()
    next(b for b in at.button if b.label == "Write the draft").click().run()
    assert not at.exception, at.exception
    labels = [b.label for b in at.get("download_button")]
    assert "Draft (Word)" in labels and "Figures (PNG and SVG)" in labels
