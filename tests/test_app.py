from pathlib import Path

import pytest

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest  # noqa: E402

import metascience  # noqa: E402

APP = str(Path(metascience.__file__).with_name("app.py"))


def test_app_renders_without_running():
    at = AppTest.from_file(APP, default_timeout=120).run()
    assert not at.exception
    assert at.title[0].value == "metascience"
    assert "cite" in at.caption[-1].value.lower()


def test_app_needs_scope():
    at = AppTest.from_file(APP, default_timeout=120).run()
    at.button[0].click().run()
    assert at.error and "ROR" in at.error[0].value


def test_app_full_run(monkeypatch, works):
    import metascience as ms

    counts = ms.oa_breakdown(works, by="year", share=False)
    monkeypatch.setattr(ms, "oa_counts", lambda **kw: counts)
    monkeypatch.setattr(ms, "fetch_works", lambda **kw: works)
    at = AppTest.from_file(APP, default_timeout=120).run()
    at.text_input[0].input("012345678")
    at.button[0].click().run()
    assert not at.exception, at.exception
    assert "4 works downloaded" in at.success[0].value
    assert len(at.tabs) == 9
