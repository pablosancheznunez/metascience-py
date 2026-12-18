import asyncio
import zipfile

import pytest

from metascience.mcp_server import Assistant, build_server


def test_assistant_answers_a_question(tmp_path):
    a = Assistant()
    with pytest.raises(ValueError, match="No works loaded"):
        a.summary()
    assert "500 works loaded" in a.load_example()
    assert "paper_mills" in a.questions()
    text = a.answer_question("paper_mills")
    assert text.startswith("# Paper mill signals") and "## Methods" in text and "Cabanac" in text
    pytest.importorskip("openpyxl")
    saved = a.save_answer(str(tmp_path / "answer"))
    assert "answer.zip" in saved
    assert "methods.md" in zipfile.ZipFile(tmp_path / "answer.zip").namelist()
    code = a.script()
    assert "ms.forensic_screen(works)" in code
    space: dict = {}
    exec(code, space)
    assert len(space["works"]) == 500


def test_server_lists_the_tools():
    pytest.importorskip("mcp")
    server = build_server()
    tools = asyncio.run(server.list_tools())
    names = {t.name for t in tools}
    assert {
        "load_example",
        "search_openalex",
        "read_files",
        "load_dois",
        "answer",
        "save_answer",
        "script",
    } <= names
