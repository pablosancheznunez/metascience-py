from pathlib import Path

import pytest

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest  # noqa: E402

import metascience  # noqa: E402

APP = str(Path(metascience.__file__).with_name("app.py"))


def start() -> AppTest:
    return AppTest.from_file(APP, default_timeout=180).run()


def test_opens_on_import() -> None:
    at = start()
    assert not at.exception
    assert at.header[0].value == "Importar datos"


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


def test_english() -> None:
    at = start()
    at.sidebar.selectbox[0].set_value("English").run()
    assert at.header[0].value == "Import data"


def test_openalex_needs_a_query() -> None:
    at = start()
    at.radio[0].set_value(at.radio[0].options[1]).run()
    at.button[0].click().run()
    assert at.error and "búsqueda" in at.error[0].value
