"""metascience leaves nothing on the computer unless a folder is given."""

from conftest import FakeResponse

from metascience import OpenAlexClient, _http


class Session:
    def __init__(self):
        self.headers, self.calls = {}, 0

    def get(self, url, params=None, timeout=None):
        self.calls += 1
        return FakeResponse({"results": [params["x"]], "pad": "x" * 300})


def test_answers_stay_in_memory(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(_http, "MEMORY_LIMIT", 1000)
    session = Session()
    first = OpenAlexClient(session=session, api_key="")
    answer = first.get("works", {"x": 1})
    answer["results"].append("changed by the caller")
    again = OpenAlexClient(session=session, api_key="")
    assert again.get("works", {"x": 1})["results"] == [1] and session.calls == 1
    assert again.last_retrieved == first.last_retrieved
    OpenAlexClient(session=session, api_key="", max_age=-1).get("works", {"x": 1})
    OpenAlexClient(session=session, api_key="", cache_dir=None).get("works", {"x": 1})
    assert session.calls == 3
    for x in (2, 1, 3):  # over the limit: the one unused for longest leaves
        again.get("works", {"x": x})
    assert session.calls == 5
    again.get("works", {"x": 1})
    assert session.calls == 5
    again.get("works", {"x": 2})
    assert session.calls == 6
    assert not list(tmp_path.iterdir())


def test_a_folder_keeps_them_between_sessions(tmp_path):
    session = Session()
    OpenAlexClient(session=session, api_key="", cache_dir=tmp_path).get("works", {"x": 1})
    _http._memory.clear()
    OpenAlexClient(session=session, api_key="", cache_dir=tmp_path).get("works", {"x": 1})
    assert session.calls == 1 and len(list(tmp_path.glob("*.json"))) == 1
