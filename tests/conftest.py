from __future__ import annotations

import json
from pathlib import Path

import pytest

from metascience import OpenAlexClient, works_to_frame

DATA = Path(__file__).parent / "data"


def load_pages() -> list[dict]:
    return json.loads((DATA / "works_pages.json").read_text(encoding="utf-8"))


class FakeResponse:
    def __init__(self, payload: dict | None = None, status_code: int = 200) -> None:
        self._payload = payload or {}
        self.status_code = status_code
        self.text = json.dumps(self._payload)

    def json(self) -> dict:
        return self._payload


class FakeSession:
    """Answers OpenAlex requests from recorded pages, keyed by cursor."""

    def __init__(self, pages: list[dict], fail_first: int = 0, status: int = 503) -> None:
        self.pages = {p["_cursor"]: p for p in pages}
        self.headers: dict[str, str] = {}
        self.calls: list[dict] = []
        self.fail_first = fail_first
        self.status = status

    def get(self, url, params=None, timeout=None):
        self.calls.append({"url": url, "params": dict(params or {})})
        if self.fail_first > 0:
            self.fail_first -= 1
            return FakeResponse({"error": "busy"}, status_code=self.status)
        return FakeResponse(self.pages[params["cursor"]])


@pytest.fixture
def pages() -> list[dict]:
    return load_pages()


@pytest.fixture
def client(pages) -> OpenAlexClient:
    return OpenAlexClient(cache_dir=None, session=FakeSession(pages), api_key="")


@pytest.fixture
def works(pages):
    return works_to_frame(w for p in pages for w in p["results"])
