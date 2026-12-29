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


def test_reference_data_can_be_updated(monkeypatch, tmp_path) -> None:
    import pandas as pd

    import metascience as pkg

    monkeypatch.setenv("METASCIENCE_DATA", str(tmp_path))
    answers = iter([["updated"], ["not updated: timeout"], ["not updated: its columns differ"]])
    monkeypatch.setattr(pkg, "update_catalogs", lambda: pd.DataFrame({"status": next(answers)}))
    at = start()
    expected = [("success", "Tables updated"), ("warning", "still in use"),
                ("warning", "newer version")]  # fmt: skip
    for kind, text in expected:
        at.button(key="reference_update").click().run()
        assert not at.exception, at.exception
        assert any(text in m.value for m in getattr(at.sidebar, kind))


def test_openalex_down_leaves_the_studio_working(monkeypatch) -> None:
    import metascience as ms

    def down(*args, **kwargs):
        raise RuntimeError("503")

    monkeypatch.setattr(ms, "enrich", down)
    at = start()
    at.button[0].click().run()  # load the example
    at.radio[0].set_value("List of DOIs").run()
    at.text_area[0].set_value("10.1000/x").run()
    next(b for b in at.main.button if b.label == "Look up").click().run()
    assert not at.exception, at.exception
    assert "503" in at.error[0].value and any("still here" in i.value for i in at.info)
    assert "500" in at.sidebar.success[0].value


def test_openalex_down_still_loads_the_export(monkeypatch) -> None:
    import metascience as ms

    def down(*args, **kwargs):
        raise RuntimeError("503")

    monkeypatch.setattr(ms, "enrich", down)
    at = start()
    at.radio[0].set_value(at.radio[0].options[3]).run()
    scopus = (b"Authors,Title,Year,Source title,Cited by,DOI,EID\n"
              b"Doe J.,A paper,2020,A journal,3,10.1000/x,2-s2.0-1\n")  # fmt: skip
    at.file_uploader[0].upload("scopus.csv", scopus, "text/csv").run()
    next(b for b in at.main.button if b.label == "Read").click().run()
    assert not at.exception, at.exception
    assert "loaded" in at.sidebar.success[0].value
    assert any("did not answer" in w.value for w in at.sidebar.warning)


def test_methods_name_the_updated_tables(monkeypatch) -> None:
    import pandas as pd

    import metascience as pkg

    row = {"catalog": "x.csv", "source": "updated",
           "retrieved": "2026-12-22T09:00:00", "sha256": "ab" * 32}  # fmt: skip
    monkeypatch.setattr(pkg, "catalog_info", lambda: pd.DataFrame([row]))
    at = start()
    at.button[0].click().run()  # load the example
    at.sidebar.radio[0].set_value(at.sidebar.radio[0].options[-1]).run()
    assert not at.exception, at.exception
    assert any("x.csv (2026-12-22, SHA-256 abababababab)" in m.value for m in at.markdown)


@pytest.mark.parametrize("n", [0, 5])
def test_works_without_a_year(n) -> None:
    import pandas as pd

    import metascience as ms

    works = ms.example_works().head(n)
    works["year"] = pd.array([pd.NA] * n, dtype="Int64")
    at = AppTest.from_file(APP, default_timeout=180)
    at.session_state["works"] = works
    at.run()
    for step in (1, 2, 3):
        at.sidebar.radio[0].set_value(at.sidebar.radio[0].options[step]).run()
        assert not at.exception, (step, at.exception)
