from __future__ import annotations

import json
import time
from collections.abc import Callable
from pathlib import Path
from types import SimpleNamespace

import pytest

from metascience import OpenAlexClient, _http, works_to_frame

DATA = Path(__file__).parent / "data"


@pytest.fixture(autouse=True)
def _no_answers_from_other_tests() -> None:
    _http._memory.clear()


def load_pages() -> list[dict]:
    return json.loads((DATA / "works_pages.json").read_text(encoding="utf-8"))


class FakeResponse:
    def __init__(self, payload: dict | None = None, status_code: int = 200,
                 headers: dict | None = None) -> None:
        self._payload = payload or {}
        self.status_code = status_code
        self.text = json.dumps(self._payload)
        self.headers = headers or {}

    def json(self) -> dict:
        return self._payload


Handler = Callable[[str, dict], "FakeResponse | dict"]


class FakeSession:
    """Answers requests with a handler(url, params) -> payload or FakeResponse.

    ``fail_first`` makes the first N calls answer ``status`` (to test retries).
    """

    def __init__(self, handler: Handler, fail_first: int = 0, status: int = 503) -> None:
        self.handler = handler
        self.headers: dict[str, str] = {}
        self.calls: list[dict] = []
        self.fail_first = fail_first
        self.status = status

    def get(self, url, params=None, timeout=None):
        params = dict(params or {})
        self.calls.append({"url": url, "params": params})
        if self.fail_first > 0:
            self.fail_first -= 1
            return FakeResponse({"error": "busy"}, status_code=self.status)
        answer = self.handler(url, params)
        return answer if isinstance(answer, FakeResponse) else FakeResponse(answer)


def works_handler(pages: list[dict]) -> Handler:
    """Serve recorded pages by cursor (with a key) or by page number (without)."""
    by_cursor = {p["_cursor"]: p for p in pages}

    def handler(url: str, params: dict):
        if "cursor" in params:
            return by_cursor[params["cursor"]]
        number = int(params["page"])
        if number > len(pages):
            return {"meta": {"count": 5}, "results": []}
        return pages[number - 1]

    return handler


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch):
    # Only metascience's HTTP layer stops waiting: patching time.sleep itself would make
    # every other waiter (Streamlit's test runner among them) spin and starve its threads.
    fake = SimpleNamespace(time=time.time, sleep=lambda s: None)
    monkeypatch.setattr("metascience._http.time", fake)


@pytest.fixture
def pages() -> list[dict]:
    return load_pages()


@pytest.fixture
def client(pages) -> OpenAlexClient:
    return OpenAlexClient(cache_dir=None, session=FakeSession(works_handler(pages)), api_key="")


@pytest.fixture
def works(pages):
    return works_to_frame(w for p in pages for w in p["results"])
